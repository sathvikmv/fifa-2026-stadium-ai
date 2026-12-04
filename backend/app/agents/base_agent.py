"""
StadiumIQ — Base Agent
Every domain agent inherits from this class.
Provides: Gemini model setup, tool registration, RAG integration,
          Pub/Sub publishing, structured logging, and retry logic.
"""
from __future__ import annotations

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator

from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)
from vertexai.generative_models import (
    Content,
    FunctionDeclaration,
    GenerationConfig,
    GenerativeModel,
    HarmBlockThreshold,
    HarmCategory,
    Part,
    Tool,
)

from app.config import get_settings
from app.services.pubsub_service import PubSubService

log = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class AgentResult:
    """Structured response from any agent method."""
    reply: str
    sources: list[str] = field(default_factory=list)
    suggested_actions: list[str] = field(default_factory=list)
    emergency: bool = False
    tool_calls_made: list[str] = field(default_factory=list)
    latency_ms: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentContext:
    """Runtime context injected into every agent call."""
    venue_id: str
    agent_name: str
    operational_state: dict[str, Any] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict)


class BaseAgent(ABC):
    """
    Abstract base for all StadiumIQ AI agents.

    Subclasses must implement:
        - system_prompt (property)
        - tool_declarations (property)
        - respond(message, context) (async method)

    Subclasses may override:
        - temperature       (default 0.2 — factual / operational)
        - max_output_tokens (default 2048)
    """

    temperature: float = 0.2
    max_output_tokens: int = 2048

    def __init__(self):
        self._pubsub = PubSubService()
        self._model: GenerativeModel | None = None
        log.info("Agent initialised: %s", self.__class__.__name__)

    # ── Abstract interface ────────────────────────────────────────────────────

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """Return the system instruction string for this agent."""
        ...

    @property
    def tool_declarations(self) -> list[FunctionDeclaration]:
        """Return Gemini FunctionDeclaration objects for this agent's tools. Override to add tools."""
        return []

    @abstractmethod
    async def respond(self, message: str, context: AgentContext, **kwargs) -> AgentResult:
        """Main entry point — process a message and return an AgentResult."""
        ...

    # ── Model access ─────────────────────────────────────────────────────────

    @property
    def model(self) -> GenerativeModel:
        """Lazy-initialise the Gemini model (one instance per agent)."""
        if self._model is None:
            tools = []
            if self.tool_declarations:
                tools = [Tool(function_declarations=self.tool_declarations)]

            self._model = GenerativeModel(
                model_name=settings.gemini_model,
                system_instruction=self.system_prompt,
                generation_config=GenerationConfig(
                    temperature=self.temperature,
                    top_p=0.8,
                    max_output_tokens=self.max_output_tokens,
                    candidate_count=1,
                ),
                safety_settings={
                    HarmCategory.HARM_CATEGORY_HARASSMENT:
                        HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
                    HarmCategory.HARM_CATEGORY_HATE_SPEECH:
                        HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
                    HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT:
                        HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
                    HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT:
                        HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
                },
                tools=tools if tools else None,
            )
        return self._model

    # ── Generation helpers ────────────────────────────────────────────────────

    @retry(
        retry=retry_if_exception_type(Exception),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        reraise=True,
    )
    async def _generate(self, prompt: str, history: list[Content] | None = None) -> str:
        """
        Generate a response from Gemini. Retries up to 3× on transient errors.
        Returns the text of the first candidate.
        """
        start = time.monotonic()

        if history:
            chat = self.model.start_chat(history=history)
            response = await asyncio.get_event_loop().run_in_executor(
                None, lambda: chat.send_message(prompt)
            )
        else:
            response = await asyncio.get_event_loop().run_in_executor(
                None, lambda: self.model.generate_content(prompt)
            )

        duration_ms = int((time.monotonic() - start) * 1000)
        log.debug(
            "Gemini generate  agent=%s  tokens_in=%s  tokens_out=%s  latency=%dms",
            self.__class__.__name__,
            getattr(response, "usage_metadata", {}).get("prompt_token_count", "?"),
            getattr(response, "usage_metadata", {}).get("candidates_token_count", "?"),
            duration_ms,
        )

        return response.text

    async def _stream_generate(
        self, prompt: str
    ) -> AsyncGenerator[str, None]:
        """Stream Gemini tokens as they are generated."""
        response = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: self.model.generate_content(prompt, stream=True),
        )
        for chunk in response:
            if chunk.text:
                yield chunk.text

    # ── Pub/Sub helpers ───────────────────────────────────────────────────────

    def publish_alert(
        self,
        venue_id: str,
        alert_type: str,
        severity: str,
        message: str,
        extra: dict | None = None,
    ) -> None:
        """Publish an alert to the agent-alerts Pub/Sub topic."""
        self._pubsub.publish_agent_alert(
            venue_id=venue_id,
            alert_type=alert_type,
            severity=severity,
            message=message,
            source_agent=self.__class__.__name__,
            extra=extra,
        )

    def publish_command(
        self,
        venue_id: str,
        command_type: str,
        target_agent: str,
        payload: dict,
    ) -> None:
        self._pubsub.publish_operational_command(
            venue_id=venue_id,
            command_type=command_type,
            target_agent=target_agent,
            payload=payload,
        )

    # ── Prompt building ───────────────────────────────────────────────────────

    @staticmethod
    def _format_history(messages: list[dict]) -> list[Content]:
        """Convert Firestore message dicts → Gemini Content history."""
        contents = []
        for msg in messages:
            role = "user" if msg.get("role") == "user" else "model"
            contents.append(Content(role=role, parts=[Part.from_text(msg.get("content", ""))]))
        return contents

    @staticmethod
    def _truncate_history(messages: list[dict], max_turns: int = 10) -> list[dict]:
        """Keep only the last N conversation turns to stay within context limits."""
        return messages[-(max_turns * 2):]
