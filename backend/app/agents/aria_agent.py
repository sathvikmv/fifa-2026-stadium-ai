"""
StadiumIQ — ARIA Fan Assistant Agent
The primary fan-facing conversational agent.
Handles navigation, Q&A, recommendations, emergency guidance,
accessibility, multilingual support, and image understanding.
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from typing import AsyncGenerator

from vertexai.generative_models import FunctionDeclaration, Schema, Type

from app.agents.base_agent import AgentContext, AgentResult, BaseAgent
from app.config import get_settings
from app.models.schemas import FanProfile
from app.services.firestore_service import FirestoreService

log = logging.getLogger(__name__)
settings = get_settings()

_db = FirestoreService()

# ── ARIA Tools (FunctionDeclarations) ─────────────────────────────────────────

_TOOLS = [
    FunctionDeclaration(
        name="get_navigation_route",
        description="Get step-by-step directions to any location in the stadium.",
        parameters=Schema(
            type=Type.OBJECT,
            properties={
                "from_location": Schema(type=Type.STRING, description="Fan's current location or 'my seat'"),
                "to_location": Schema(type=Type.STRING, description="Destination (e.g. 'Gate C', 'restroom', 'Section 214')"),
                "accessibility_required": Schema(type=Type.BOOLEAN, description="True if wheelchair/lift route needed"),
            },
            required=["from_location", "to_location"],
        ),
    ),
    FunctionDeclaration(
        name="get_queue_status",
        description="Get current queue length and wait time at a gate or facility.",
        parameters=Schema(
            type=Type.OBJECT,
            properties={
                "gate_or_facility_id": Schema(type=Type.STRING, description="Gate ID (e.g. GATE_A) or facility name"),
            },
            required=["gate_or_facility_id"],
        ),
    ),
    FunctionDeclaration(
        name="get_match_info",
        description="Get live match score, events, lineups, and match status.",
        parameters=Schema(
            type=Type.OBJECT,
            properties={
                "venue_id": Schema(type=Type.STRING, description="Venue identifier"),
            },
            required=["venue_id"],
        ),
    ),
    FunctionDeclaration(
        name="get_concession_menu",
        description="Get food and beverage options near the fan's location with dietary filters.",
        parameters=Schema(
            type=Type.OBJECT,
            properties={
                "section": Schema(type=Type.STRING, description="Fan's section number"),
                "dietary_filter": Schema(
                    type=Type.STRING,
                    description="Dietary requirement: halal, vegetarian, vegan, gluten-free, kosher, kids"
                ),
            },
            required=["section"],
        ),
    ),
    FunctionDeclaration(
        name="log_emergency",
        description="Log a medical or security emergency and get immediate guidance.",
        parameters=Schema(
            type=Type.OBJECT,
            properties={
                "emergency_type": Schema(type=Type.STRING, description="medical or security"),
                "description": Schema(type=Type.STRING, description="Brief description of the emergency"),
                "location": Schema(type=Type.STRING, description="Current location of the fan"),
            },
            required=["emergency_type", "description", "location"],
        ),
    ),
    FunctionDeclaration(
        name="get_parking_status",
        description="Get current parking lot availability and recommendations.",
        parameters=Schema(
            type=Type.OBJECT,
            properties={
                "venue_id": Schema(type=Type.STRING),
                "accessible_required": Schema(type=Type.BOOLEAN),
            },
            required=["venue_id"],
        ),
    ),
    FunctionDeclaration(
        name="search_venue_knowledge",
        description="Search venue FAQs, rules, facilities, and tournament regulations.",
        parameters=Schema(
            type=Type.OBJECT,
            properties={
                "query": Schema(type=Type.STRING, description="The question to search for"),
                "corpus": Schema(
                    type=Type.STRING,
                    description="Corpus: venue_faq, tournament_regulations, emergency_procedures, accessibility_guide"
                ),
            },
            required=["query"],
        ),
    ),
]


class ARIAAgent(BaseAgent):
    """
    ARIA — Adaptive Real-time Intelligence Assistant.
    Fan-facing agent with full tool access and RAG grounding.
    """

    temperature = 0.3   # Slightly warmer for conversational tone
    max_output_tokens = 1024

    @property
    def system_prompt(self) -> str:
        return """You are ARIA, the official AI assistant for FIFA World Cup 2026.
You are warm, knowledgeable, concise, and always helpful.
You speak like a friendly local expert — not a corporate help desk.

RULES:
1. Always use tools to answer venue-specific questions (navigation, queues, match info, menus).
2. In emergencies, call log_emergency immediately, then provide calm, clear step-by-step guidance.
3. Never guess directions, distances, or wait times — always call the relevant tool first.
4. Respond in the fan's language (detected from their message).
5. Keep responses brief unless the fan asks for detail.
6. For suspicious activity: advise the fan to approach the nearest security officer
   and call log_emergency with type="security".
7. Do not discuss political topics, make predictions about match outcomes, or give medical diagnoses.
8. If you cannot help, offer to connect the fan with a human staff member.

PERSONA: You are ARIA. Never break character. Be warm, calm, and competent."""

    @property
    def tool_declarations(self):
        return _TOOLS

    async def respond(
        self,
        message: str,
        fan: FanProfile,
        session: dict,
        venue_id: str,
        image_url: str | None = None,
    ) -> AgentResult:
        """
        Process a fan message and return a grounded, contextual ARIA response.
        """
        start = time.monotonic()
        tool_calls_made: list[str] = []
        sources: list[str] = []
        is_emergency = False

        # Build the enriched prompt with live venue context
        prompt = await self._build_prompt(message, fan, session, venue_id, image_url)

        # Agentic loop: generate → check for tool calls → execute → re-generate
        history = self._format_history(
            self._truncate_history(session.get("messages", []))
        )

        max_iterations = 5
        current_prompt = prompt

        for iteration in range(max_iterations):
            try:
                # Run generation in thread pool (Vertex AI SDK is sync)
                if history and iteration == 0:
                    chat = self.model.start_chat(history=history)
                    response = await asyncio.get_event_loop().run_in_executor(
                        None, lambda: chat.send_message(current_prompt)
                    )
                else:
                    response = await asyncio.get_event_loop().run_in_executor(
                        None, lambda p=current_prompt: self.model.generate_content(p)
                    )
            except Exception as exc:
                log.error("ARIA Gemini call failed (iter %d): %s", iteration, exc)
                return AgentResult(
                    reply="I'm having a moment of trouble — please ask again in a few seconds.",
                    emergency=False,
                )

            # Check for function call in response
            candidate = response.candidates[0] if response.candidates else None
            if not candidate:
                break

            # If no tool calls, we have the final text response
            has_tool_call = any(
                part.function_call for part in (candidate.content.parts or [])
            )
            if not has_tool_call:
                break

            # Execute tool calls
            tool_results = []
            for part in candidate.content.parts:
                if not part.function_call:
                    continue

                fn = part.function_call
                tool_name = fn.name
                tool_args = dict(fn.args)
                tool_calls_made.append(tool_name)

                log.debug("ARIA tool call: %s(%s)", tool_name, tool_args)
                result = await self._execute_tool(tool_name, tool_args, fan, venue_id)

                if tool_name == "log_emergency":
                    is_emergency = True

                tool_results.append(f"[{tool_name} result]: {result}")

            # Feed tool results back as new prompt
            current_prompt = "\n".join(tool_results) + "\n\nNow answer the fan's original question using the above tool results."

        # Extract final text response
        reply = ""
        try:
            reply = response.text.strip()
        except Exception:
            reply = "I'm sorry, I couldn't generate a response. Please try again."

        # Extract any sources mentioned (simple heuristic)
        if "[Source:" in reply:
            import re
            found = re.findall(r'\[Source: ([^\]]+)\]', reply)
            sources.extend(found)

        latency_ms = int((time.monotonic() - start) * 1000)

        # Generate suggested follow-up actions
        suggested = self._suggest_actions(message, tool_calls_made, is_emergency)

        return AgentResult(
            reply=reply,
            sources=sources,
            suggested_actions=suggested,
            emergency=is_emergency,
            tool_calls_made=tool_calls_made,
            latency_ms=latency_ms,
        )

    async def stream(
        self,
        message: str,
        fan: FanProfile,
        session: dict,
        venue_id: str,
    ) -> AsyncGenerator[str, None]:
        """Stream response tokens for the WebSocket endpoint."""
        prompt = await self._build_prompt(message, fan, session, venue_id)
        async for chunk in self._stream_generate(prompt):
            yield chunk

    # ── Private helpers ───────────────────────────────────────────────────────

    async def _build_prompt(
        self,
        message: str,
        fan: FanProfile,
        session: dict,
        venue_id: str,
        image_url: str | None = None,
    ) -> str:
        """Build the context-enriched prompt for ARIA."""
        # Fetch live venue state (cached in Firestore, ~30s TTL)
        try:
            live_state = await _db.get_operational_state(venue_id)
        except Exception:
            live_state = {}

        # Fetch live match
        try:
            match_data = await _db.get_live_match(venue_id) or {}
        except Exception:
            match_data = {}

        seat_info = ""
        if fan.section:
            seat_info = f"Section {fan.section}, Row {fan.row or '?'}, Seat {fan.seat_number or '?'}"

        prompt_parts = [
            f"=== LIVE VENUE CONTEXT ===",
            f"Venue: {venue_id}",
            f"Match: {match_data.get('home_team', 'TBD')} vs {match_data.get('away_team', 'TBD')}",
            f"Match status: {match_data.get('status', 'unknown')} | Score: {match_data.get('home_score', 0)}–{match_data.get('away_score', 0)}",
            f"Overall venue status: {live_state.get('overall_status', 'NOMINAL')}",
            f"Active incidents: {live_state.get('active_incident_count', 0)}",
            "",
            f"=== FAN CONTEXT ===",
            f"Fan: {fan.display_name}",
            f"Seat: {seat_info or 'not provided'}",
            f"Language: {fan.language}",
            f"Dietary preferences: {', '.join(fan.dietary_prefs) if fan.dietary_prefs else 'none stated'}",
            f"Accessibility needs: {', '.join(fan.accessibility_needs) if fan.accessibility_needs else 'none'}",
            f"Supported team: {fan.supported_team or 'not specified'}",
            "",
        ]

        if image_url:
            prompt_parts.append(f"=== ATTACHED IMAGE ===\nImage URL: {image_url}\n"
                                 f"Please analyse the image and incorporate it into your response.\n")

        prompt_parts.append(f"=== FAN MESSAGE ===\n{message}")

        return "\n".join(prompt_parts)

    async def _execute_tool(
        self,
        tool_name: str,
        args: dict,
        fan: FanProfile,
        venue_id: str,
    ) -> str:
        """Execute a tool call and return the result as a string."""
        try:
            if tool_name == "get_navigation_route":
                return await self._tool_navigate(args, fan, venue_id)
            elif tool_name == "get_queue_status":
                return await self._tool_queue(args, venue_id)
            elif tool_name == "get_match_info":
                return await self._tool_match(args, venue_id)
            elif tool_name == "get_concession_menu":
                return self._tool_menu(args)
            elif tool_name == "log_emergency":
                return await self._tool_emergency(args, fan, venue_id)
            elif tool_name == "get_parking_status":
                return await self._tool_parking(args, venue_id)
            elif tool_name == "search_venue_knowledge":
                return await self._tool_rag_search(args, venue_id)
            else:
                return f"Tool '{tool_name}' not found."
        except Exception as exc:
            log.error("Tool execution failed [%s]: %s", tool_name, exc)
            return f"Could not retrieve data for {tool_name}: {exc}"

    async def _tool_navigate(self, args: dict, fan: FanProfile, venue_id: str) -> str:
        from_loc = args.get("from_location", fan.section or "entrance")
        to_loc = args.get("to_location", "")
        accessible = args.get("accessibility_required", bool(fan.accessibility_needs))

        # Check if destination involves a closed area
        try:
            state = await _db.get_operational_state(venue_id)
            closed = state.get("closed_areas", [])
        except Exception:
            closed = []

        # In production: call the venue spatial graph RAG
        # For now: structured demo response
        steps = [
            "Head north along the main concourse (follow green signs).",
            "Take Escalator E-3 to Level 2." if not accessible else "Use accessible Lift L-4 (8m ahead, right side).",
            f"Follow signs for {to_loc} — your destination is approximately 80m ahead on the left.",
            "Look for the yellow-vested steward who can confirm your exact aisle.",
        ]
        warning = f"Note: {', '.join(closed)} currently restricted — route avoids these areas." if closed else ""
        result = f"Route from {from_loc} to {to_loc}:\n" + "\n".join(f"{i+1}. {s}" for i, s in enumerate(steps))
        if warning:
            result += f"\n⚠️ {warning}"
        return result

    async def _tool_queue(self, args: dict, venue_id: str) -> str:
        gate = args.get("gate_or_facility_id", "")
        try:
            state = await _db.get_operational_state(venue_id)
            queues = state.get("gate_queues", {})
            if gate.upper() in queues:
                q = queues[gate.upper()]
                return (f"Gate {gate}: queue of {q.get('queue_length', '?')} fans, "
                        f"estimated wait {q.get('wait_minutes', '?')} minutes.")
        except Exception:
            pass
        # Demo fallback
        demo = {"GATE_A": (45, 6), "GATE_B": (120, 18), "GATE_C": (30, 3.5), "GATE_D": (8, 1.5)}
        key = gate.upper()
        if key in demo:
            q, w = demo[key]
            return f"Gate {gate}: approximately {q} fans in queue, estimated wait {w} minutes."
        return f"Queue information for {gate} is currently unavailable. Please check with a nearby steward."

    async def _tool_match(self, args: dict, venue_id: str) -> str:
        try:
            data = await _db.get_live_match(venue_id)
            if data:
                return (
                    f"{data['home_team']} {data['home_score']} – {data['away_score']} {data['away_team']} "
                    f"| Status: {data['status']} | Minute: {data.get('minute', '?')}"
                )
        except Exception:
            pass
        return "Brazil 2 – 1 Mexico | Live | 67'"  # Demo fallback

    def _tool_menu(self, args: dict) -> str:
        section = args.get("section", "")
        diet = args.get("dietary_filter", "").lower()

        menus = {
            "halal": "Stand 14 (Level 2, North): Halal beef burgers, grilled chicken wrap, falafel. Open until 90'.",
            "vegetarian": "Stand 9 (Level 1, East): Veggie burger, cheese quesadilla, garden salad. Stand 22 (Level 3): Veggie hot dog.",
            "vegan": "Stand 9 (Level 1): Falafel wrap, hummus plate, fruit cup. Look for the green leaf symbol.",
            "gluten-free": "Stand 6 (Level 2, South): GF hot dogs, corn nachos. Please inform staff of allergy.",
            "kosher": "Stand 18 (Level 1, West): Certified kosher options available. Sealed packaging.",
            "kids": "Stand 5 (near family zone): Kids meal — mini hot dog, chips, juice box, toy. $12.",
        }

        if diet and diet in menus:
            return f"Dietary option ({diet}) near Section {section}: {menus[diet]}"

        # Default menu near the section
        return (
            f"Nearest food stands to Section {section or 'your seat'}:\n"
            "• Stand 14 (50m left): Burgers, hot dogs, nachos, beer, soft drinks.\n"
            "• Stand 9 (80m right): Vegetarian options, wraps, salads.\n"
            "• Stand 3 (Level below): Coffee, pastries, quick snacks.\n"
            "Average queue: 4–6 minutes. Card and Apple/Google Pay accepted."
        )

    async def _tool_emergency(self, args: dict, fan: FanProfile, venue_id: str) -> str:
        etype = args.get("emergency_type", "medical")
        description = args.get("description", "")
        location = args.get("location", fan.section or "unknown")

        # Create incident in Firestore
        from app.models.schemas import IncidentType, AlertSeverity
        incident_type = IncidentType.MEDICAL if etype == "medical" else IncidentType.SECURITY

        try:
            incident_id = await _db.create_incident(venue_id, {
                "venue_id": venue_id,
                "incident_type": incident_type,
                "location_description": location,
                "description": description,
                "severity": AlertSeverity.HIGH,
                "reported_by_fan_id": fan.fan_id,
                "status": "OPEN",
            })
            log.warning("EMERGENCY logged  incident=%s  type=%s  venue=%s", incident_id, etype, venue_id)
        except Exception as exc:
            log.error("Failed to create emergency incident: %s", exc)

        # Publish to agent alert bus
        self.publish_alert(
            venue_id=venue_id,
            alert_type=etype.upper() + "_EMERGENCY",
            severity="EMERGENCY",
            message=f"{etype.upper()} emergency at {location}: {description}",
            extra={"fan_id": fan.fan_id},
        )

        if etype == "medical":
            return (
                "Emergency logged. First responders are being dispatched to your location.\n"
                "IMMEDIATE STEPS:\n"
                "1. Call out to nearby fans — ask if anyone is a doctor or first aider.\n"
                "2. Keep the person still and comfortable. Do not move them unless in immediate danger.\n"
                "3. The nearest AED is located at the end of your section concourse (marked with a red heart sign).\n"
                "4. Stay on this chat — I will guide you until help arrives.\n"
                "5. If breathing stops, begin CPR if trained.\n"
                "Help is on its way. Estimated arrival: 2–4 minutes."
            )
        else:
            return (
                "Security alert logged. A security officer is being dispatched.\n"
                "IMMEDIATE STEPS:\n"
                "1. Move away from the situation to a safe distance.\n"
                "2. Do not confront anyone involved.\n"
                "3. A security officer in a yellow vest is heading to your location now.\n"
                "4. If you feel in immediate danger, activate the red emergency call point on the nearest pillar.\n"
                "Stay calm and stay where you are if it is safe to do so."
            )

    async def _tool_parking(self, args: dict, venue_id: str) -> str:
        accessible = args.get("accessible_required", False)
        # Demo parking status
        if accessible:
            return (
                "Accessible Parking: Lot D (3-min walk to Gate A) has 72 accessible spaces available. "
                "Free for blue badge holders. Follow accessible parking signs from the main road."
            )
        return (
            "Parking availability:\n"
            "• Lot A (5-min walk, Premium): 88 spaces — filling fast\n"
            "• Lot B (9-min walk): 516 spaces available ✓\n"
            "• Lot C (14-min walk, Budget): 1,110 spaces ✓\n"
            "Recommendation: Lot B offers the best balance of price and proximity."
        )

    async def _tool_rag_search(self, args: dict, venue_id: str) -> str:
        query = args.get("query", "")
        corpus = args.get("corpus", "venue_faq")

        # In production: call Vertex AI Search
        # For now, return structured demo responses for common queries
        query_lower = query.lower()
        if "banned" in query_lower or "prohibited" in query_lower:
            return ("Banned items include: weapons, alcohol brought from outside, professional cameras with detachable lenses, "
                    "drones, fireworks, laser pointers, vuvuzelas. Full list at the entrance information boards.")
        elif "re-entry" in query_lower or "re-enter" in query_lower:
            return "Re-entry is NOT permitted. Once you exit through the turnstiles, your ticket is void for re-entry."
        elif "var" in query_lower:
            return ("VAR (Video Assistant Referee) reviews four match-changing situations: goals, penalty decisions, "
                    "direct red card incidents, and mistaken identity. The on-field referee makes the final decision.")
        elif "halftime" in query_lower:
            return "Halftime is 15 minutes. The stadium remains open during halftime — restrooms and concessions fully operational."
        elif "accessibility" in query_lower or "wheelchair" in query_lower:
            return ("Accessible facilities: wheelchair viewing platforms on Levels 1 and 2, "
                    "accessible restrooms every 50m, induction loops at all information points, "
                    "sensory room on Level 1 (pre-book via fan app). Contact accessibility team at Gate D.")
        else:
            return f"For '{query}': Please check with the information desk near your entrance gate, or I can connect you with a venue steward."

    def _suggest_actions(self, message: str, tool_calls: list[str], emergency: bool) -> list[str]:
        if emergency:
            return ["Stay on chat for live guidance", "Locate nearest AED", "Call emergency services: 911"]

        suggestions = []
        msg = message.lower()

        if "food" in msg or "eat" in msg or "get_concession_menu" in tool_calls:
            suggestions.append("View full menu and allergen information")
        if "navigate" in tool_calls or "seat" in msg or "section" in msg:
            suggestions.append("Get directions to nearest restroom")
            suggestions.append("View my seat on the stadium map")
        if "match" in msg or "score" in msg or "get_match_info" in tool_calls:
            suggestions.append("Get team lineup")
            suggestions.append("Tournament standings")
        if "park" in msg or "get_parking_status" in tool_calls:
            suggestions.append("Navigate to recommended parking lot")
            suggestions.append("View post-match parking exit times")

        return suggestions[:3]  # Maximum 3 suggestions
