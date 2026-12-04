"""
StadiumIQ — RAG Retrieval Service
Hybrid retrieval: Vertex AI Search (keyword + semantic) + live Firestore context injection.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from cachetools import TTLCache
from google.cloud import discoveryengine_v1 as discoveryengine

from app.config import get_settings
from app.services.firestore_service import FirestoreService

log = logging.getLogger(__name__)
settings = get_settings()

# Intent → corpus routing table
CORPUS_ROUTING: dict[str, list[str]] = {
    "navigation":     ["stadium_maps"],
    "emergency":      ["emergency_procedures", "stadium_maps"],
    "medical":        ["medical_sops", "emergency_procedures"],
    "food":           ["food_menus", "stadium_maps"],
    "transport":      ["transport_schedules"],
    "match_info":     ["tournament_regulations"],
    "accessibility":  ["accessibility_guide", "stadium_maps"],
    "rules":          ["tournament_regulations"],
    "parking":        ["venue_faq", "stadium_maps"],
    "general":        ["venue_faq"],
}

# Simple context cache — avoids re-fetching Firestore on every request
_context_cache: TTLCache = TTLCache(maxsize=64, ttl=30)  # 30-second TTL


@dataclass
class RetrievedChunk:
    chunk_id: str
    content: str
    source: str
    score: float
    corpus: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class RAGResult:
    chunks: list[RetrievedChunk]
    live_context: dict[str, Any]
    grounded_prompt: str
    sources: list[str]


@lru_cache
def _get_search_client() -> discoveryengine.SearchServiceClient:
    return discoveryengine.SearchServiceClient()


class RAGService:
    """
    Orchestrates hybrid retrieval and grounded prompt construction
    for all StadiumIQ agents and ARIA.
    """

    def __init__(self):
        self._search = _get_search_client()
        self._db = FirestoreService()

    async def retrieve_and_ground(
        self,
        query: str,
        venue_id: str,
        intent: str = "general",
        fan_context: dict | None = None,
        max_chunks: int = 5,
    ) -> RAGResult:
        """
        Full RAG pipeline:
        1. Route to relevant corpora based on intent
        2. Retrieve top-K chunks from Vertex AI Search
        3. Fetch live venue context from Firestore (cached 30s)
        4. Build grounded prompt
        """
        # Step 1: Corpus routing
        corpora = CORPUS_ROUTING.get(intent, ["venue_faq"])

        # Step 2: Retrieve from each corpus
        all_chunks: list[RetrievedChunk] = []
        for corpus in corpora:
            chunks = await self._search_corpus(query, corpus, venue_id, top_k=max_chunks)
            all_chunks.extend(chunks)

        # Deduplicate and rank by score
        seen = set()
        unique_chunks = []
        for c in sorted(all_chunks, key=lambda x: x.score, reverse=True):
            if c.chunk_id not in seen:
                seen.add(c.chunk_id)
                unique_chunks.append(c)

        top_chunks = unique_chunks[:max_chunks]

        # Step 3: Fetch live context
        live_ctx = await self._get_live_context(venue_id)

        # Step 4: Build grounded prompt
        prompt = self._build_grounded_prompt(query, top_chunks, live_ctx, fan_context or {})

        sources = list({c.source for c in top_chunks})

        return RAGResult(
            chunks=top_chunks,
            live_context=live_ctx,
            grounded_prompt=prompt,
            sources=sources,
        )

    async def _search_corpus(
        self,
        query: str,
        corpus_name: str,
        venue_id: str,
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        """Search a Vertex AI Search data store for relevant chunks."""
        data_store_id = settings.data_store_map.get(corpus_name)
        if not data_store_id:
            log.warning("No data store configured for corpus: %s", corpus_name)
            return []

        try:
            serving_config = (
                f"projects/{settings.google_cloud_project}"
                f"/locations/{settings.vertex_search_location}"
                f"/collections/{settings.vertex_search_collection}"
                f"/dataStores/{data_store_id}"
                f"/servingConfigs/default_config"
            )

            request = discoveryengine.SearchRequest(
                serving_config=serving_config,
                query=query,
                page_size=top_k,
                content_search_spec=discoveryengine.SearchRequest.ContentSearchSpec(
                    snippet_spec=discoveryengine.SearchRequest.ContentSearchSpec.SnippetSpec(
                        return_snippet=True,
                        max_snippet_count=2,
                    ),
                    extractive_content_spec=discoveryengine.SearchRequest.ContentSearchSpec.ExtractiveContentSpec(
                        max_extractive_answer_count=2,
                        max_extractive_segment_count=3,
                    ),
                ),
                filter=f'venue_id: ANY("{venue_id}", "global")',
                query_expansion_spec=discoveryengine.SearchRequest.QueryExpansionSpec(
                    condition=discoveryengine.SearchRequest.QueryExpansionSpec.Condition.AUTO
                ),
            )

            response = self._search.search(request)

            chunks = []
            for i, result in enumerate(response.results):
                doc = result.document
                content = ""

                # Extract content from snippets or extractive segments
                for snippet in result.chunk.get("snippets", []):
                    content += snippet.get("snippet", "") + " "

                if not content and doc.struct_data:
                    content = str(doc.struct_data.get("content", ""))[:500]

                if content.strip():
                    chunks.append(RetrievedChunk(
                        chunk_id=doc.id,
                        content=content.strip(),
                        source=f"{corpus_name}: {doc.id}",
                        score=1.0 / (i + 1),  # Rank-based score
                        corpus=corpus_name,
                        metadata={"venue_id": venue_id, "corpus": corpus_name},
                    ))

            log.debug("Retrieved %d chunks from corpus=%s for query='%s...'",
                      len(chunks), corpus_name, query[:40])
            return chunks

        except Exception as exc:
            log.warning("Vertex AI Search failed for corpus=%s: %s", corpus_name, exc)
            # Fall back to demo chunks for development
            return self._demo_chunks(query, corpus_name, venue_id)

    async def _get_live_context(self, venue_id: str) -> dict[str, Any]:
        """Fetch live operational state. Cached for 30 seconds."""
        cache_key = f"live_ctx_{venue_id}"
        if cache_key in _context_cache:
            return _context_cache[cache_key]

        try:
            state = await self._db.get_operational_state(venue_id)
            match_data = await self._db.get_live_match(venue_id) or {}

            ctx = {
                "overall_status": state.get("overall_status", "NOMINAL"),
                "open_gates": state.get("open_gates", ["A", "B", "C", "D"]),
                "closed_areas": state.get("closed_areas", []),
                "active_incident_count": state.get("active_incident_count", 0),
                "match_status": match_data.get("status", "scheduled"),
                "match_score": f"{match_data.get('home_score', 0)}–{match_data.get('away_score', 0)}",
                "match_home": match_data.get("home_team", "Home"),
                "match_away": match_data.get("away_team", "Away"),
                "elevators": state.get("elevators", {}),
                "gate_queues": state.get("gate_queues", {}),
            }
            _context_cache[cache_key] = ctx
            return ctx

        except Exception as exc:
            log.warning("Could not fetch live context for %s: %s", venue_id, exc)
            return {"overall_status": "NOMINAL", "active_incident_count": 0}

    @staticmethod
    def _build_grounded_prompt(
        query: str,
        chunks: list[RetrievedChunk],
        live_ctx: dict,
        fan_ctx: dict,
    ) -> str:
        """Assemble the full grounded prompt for Gemini."""
        context_block = ""
        if chunks:
            context_block = "=== RETRIEVED KNOWLEDGE ===\n"
            for i, chunk in enumerate(chunks, 1):
                context_block += f"[{i}] Source: {chunk.source}\n{chunk.content}\n\n"

        live_block = f"""=== LIVE VENUE STATUS ===
Overall status: {live_ctx.get('overall_status', 'NOMINAL')}
Open gates: {', '.join(live_ctx.get('open_gates', []))}
Closed/restricted: {', '.join(live_ctx.get('closed_areas', [])) or 'None'}
Active incidents: {live_ctx.get('active_incident_count', 0)}
Match: {live_ctx.get('match_home')} {live_ctx.get('match_score')} {live_ctx.get('match_away')}
Match status: {live_ctx.get('match_status', 'unknown')}
"""

        fan_block = ""
        if fan_ctx:
            fan_block = f"""=== FAN CONTEXT ===
Name: {fan_ctx.get('display_name', 'Fan')}
Seat: Section {fan_ctx.get('section', '?')}, Row {fan_ctx.get('row', '?')}
Language: {fan_ctx.get('language', 'en')}
Dietary: {fan_ctx.get('dietary_prefs', 'none')}
Accessibility: {fan_ctx.get('accessibility_needs', 'none')}
"""

        return f"""{context_block}{live_block}{fan_block}
=== QUESTION ===
{query}

=== INSTRUCTIONS ===
Answer using the retrieved knowledge and live status above.
Cite sources as [1], [2] etc. when using retrieved content.
If information is not in the context, say so — do not guess.
"""

    @staticmethod
    def _demo_chunks(query: str, corpus: str, venue_id: str) -> list[RetrievedChunk]:
        """Return demo chunks when Vertex AI Search is not configured."""
        demo_content = {
            "stadium_maps": f"The {venue_id} stadium has 4 main levels. "
                            "Gate A (North), Gate B (South), Gate C (East), Gate D (Accessible). "
                            "Escalators at all gate entrances. Lifts L-1 through L-4 for accessible access. "
                            "Restrooms every 40m on each level. First aid posts at Sections 104, 204, 304.",
            "emergency_procedures": "In case of emergency: proceed calmly to the nearest exit (green signs). "
                                    "Do not use elevators. Assembly point: Outer perimeter, marked with orange flags. "
                                    "Emergency call points on every pillar (red button).",
            "venue_faq": "Re-entry is not permitted. Banned items include weapons, outside alcohol, and drones. "
                         "Lost property: Gate A information desk. Smoking: Designated areas outside the stadium only.",
            "tournament_regulations": "FIFA World Cup 2026 — 104 matches across 16 venues in USA, Canada, Mexico. "
                                      "Group stage: 3 points for win, 1 for draw, 0 for loss. "
                                      "VAR reviews goals, penalties, red cards, and mistaken identity.",
            "food_menus": "Concession stands on all levels. Halal: Stand 14. Vegetarian: Stand 9. "
                          "Vegan: Stand 9 (green leaf symbol). Gluten-free: Stand 6. Kids meal: Stand 5. "
                          "Card, Apple Pay, Google Pay accepted. Average queue: 4–6 minutes.",
            "accessibility_guide": "Wheelchair access: Gates A and D (step-free). Viewing platforms: Levels 1 and 2. "
                                   "Accessible restrooms every 50m. Sensory room: Level 1 near Gate D. "
                                   "Induction loops: all information points. Assistance: Gate D accessibility desk.",
            "transport_schedules": "Metro: Line 2 to Stadium North Station (every 8 min on match days). "
                                   "Shuttle buses: every 15 minutes from City Centre. "
                                   "Park & Ride: Lot E (free shuttle). Ride-share zone: East Entrance.",
            "medical_sops": "First aid posts: Sections 104, 204, 304, 404. AED units at every entry gate and first aid post. "
                            "Medical emergency: call security on +1-800-STADIUM or use red emergency call point.",
        }

        content = demo_content.get(corpus, f"Information from {corpus} for {venue_id}.")
        return [
            RetrievedChunk(
                chunk_id=f"demo_{corpus}_001",
                content=content,
                source=f"{corpus} (demo data)",
                score=0.85,
                corpus=corpus,
                metadata={"venue_id": venue_id, "demo": True},
            )
        ]


# Classify query intent from message text
def classify_intent(message: str) -> str:
    """Simple rule-based intent classifier. Replace with Vertex AI NLP in production."""
    msg = message.lower()
    if any(w in msg for w in ["navigate", "get to", "find", "where is", "directions", "how do i get"]):
        return "navigation"
    if any(w in msg for w in ["emergency", "help", "hurt", "accident", "fire", "danger"]):
        return "emergency"
    if any(w in msg for w in ["doctor", "medical", "sick", "injured", "ambulance", "pain"]):
        return "medical"
    if any(w in msg for w in ["food", "eat", "drink", "menu", "burger", "halal", "vegan", "allergy"]):
        return "food"
    if any(w in msg for w in ["bus", "metro", "train", "shuttle", "taxi", "uber", "transport", "travel"]):
        return "transport"
    if any(w in msg for w in ["score", "goal", "match", "kickoff", "lineup", "team", "player"]):
        return "match_info"
    if any(w in msg for w in ["wheelchair", "accessible", "lift", "elevator", "disability"]):
        return "accessibility"
    if any(w in msg for w in ["rule", "offside", "var", "penalty", "regulation", "allowed"]):
        return "rules"
    if any(w in msg for w in ["park", "parking", "car", "lot"]):
        return "parking"
    return "general"
