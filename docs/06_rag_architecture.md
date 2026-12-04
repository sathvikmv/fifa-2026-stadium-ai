# Section 6 — RAG Architecture

## Overview

StadiumIQ's Retrieval-Augmented Generation (RAG) pipeline ensures every Gemini-generated response is **grounded in verified, current, venue-specific knowledge** — not hallucinated. Without RAG, a model asked "Where is the nearest accessible restroom from Section 215?" would guess. With RAG, it retrieves the exact floor plan data, checks real-time elevator status, and returns a precise, navigable answer in the fan's language.

The pipeline is built on a **three-tier retrieval architecture**:
1. **Vertex AI Search** — semantic search over structured and unstructured document corpora (the primary retrieval layer)
2. **Vertex AI Vector Search** — dense vector similarity for semantic matching beyond keyword overlap
3. **Firestore live context injection** — real-time operational state appended to every prompt (crowd density, active incidents, open/closed gates) at query time

---

## RAG System Architecture

```
╔══════════════════════════════════════════════════════════════════════════════════╗
║                        STADIUMIQ RAG PIPELINE                                  ║
╠══════════════════════════════════════════════════════════════════════════════════╣
║                                                                                  ║
║  INGESTION PHASE (offline, scheduled)                                           ║
║  ─────────────────────────────────────────────────────────────────────────────  ║
║                                                                                  ║
║  Source Documents                                                                ║
║  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐                 ║
║  │  PDF Documents  │  │  HTML/Web Pages │  │  Structured CSV │                 ║
║  │  Floor plans    │  │  Transit sites  │  │  Food menus     │                 ║
║  │  SOPs, Manuals  │  │  City transport │  │  Schedules      │                 ║
║  │  FIFA rulebook  │  │  FAQ pages      │  │  Accessibility  │                 ║
║  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘                 ║
║           │                   │                     │                           ║
║           └───────────────────┴─────────────────────┘                           ║
║                               │                                                  ║
║                               ▼                                                  ║
║  ┌────────────────────────────────────────────────────────────────────────────┐  ║
║  │                    DOCUMENT PROCESSING PIPELINE                            │  ║
║  │                                                                            │  ║
║  │  Cloud Storage (raw docs) → Document AI (PDF parsing, OCR)                │  ║
║  │      → Chunking (512 token chunks, 50 token overlap)                      │  ║
║  │      → Metadata extraction (venue_id, doc_type, language, last_updated)   │  ║
║  │      → Embeddings: text-embedding-004 (768 dimensions)                    │  ║
║  │      → Vertex AI Search: indexed for semantic + keyword hybrid search     │  ║
║  │      → Vertex AI Vector Search: dense vectors for similarity queries      │  ║
║  └────────────────────────────────────────────────────────────────────────────┘  ║
║                                                                                  ║
║  RETRIEVAL PHASE (online, per query)                                            ║
║  ─────────────────────────────────────────────────────────────────────────────  ║
║                                                                                  ║
║  Fan/Agent Query                                                                 ║
║       │                                                                          ║
║       ▼                                                                          ║
║  ┌───────────────────┐                                                           ║
║  │  Query Processing │                                                           ║
║  │  • Language det.  │                                                           ║
║  │  • Query classify │                                                           ║
║  │  • Intent extract │                                                           ║
║  │  • Entity extract │                                                           ║
║  └────────┬──────────┘                                                           ║
║           │                                                                      ║
║    ┌──────┴──────────────────────────────────────────┐                          ║
║    │                                                  │                          ║
║    ▼                                                  ▼                          ║
║  ┌──────────────────────┐               ┌────────────────────────────┐          ║
║  │ Vertex AI Search     │               │ Firestore Live Context     │          ║
║  │ (Document Retrieval) │               │ (Real-Time State Injection)│          ║
║  │                      │               │                            │          ║
║  │ Top-K=5 chunks from  │               │ • Current crowd density    │          ║
║  │ relevant corpus      │               │ • Open/closed gates        │          ║
║  │                      │               │ • Active incidents         │          ║
║  │ + Vertex AI Vector   │               │ • Live match score         │          ║
║  │   Search re-ranking  │               │ • Queue wait times         │          ║
║  └──────────┬───────────┘               └───────────┬────────────────┘          ║
║             │                                       │                            ║
║             └─────────────────┬─────────────────────┘                           ║
║                               │                                                  ║
║                               ▼                                                  ║
║  ┌────────────────────────────────────────────────────────────────────────────┐  ║
║  │                    GROUNDED PROMPT CONSTRUCTION                            │  ║
║  │                                                                            │  ║
║  │  [SYSTEM PROMPT: agent role, rules, persona]                               │  ║
║  │  [RETRIEVED CONTEXT: top-5 document chunks with source citations]         │  ║
║  │  [LIVE STATE: current venue operational snapshot]                          │  ║
║  │  [CONVERSATION HISTORY: last N turns]                                      │  ║
║  │  [USER QUERY: current question]                                            │  ║
║  └──────────────────────────────┬─────────────────────────────────────────────┘  ║
║                                 │                                                ║
║                                 ▼                                                ║
║                    ┌────────────────────────┐                                   ║
║                    │   Gemini 2.5 Pro        │                                   ║
║                    │   Grounded Generation   │                                   ║
║                    └────────────┬────────────┘                                   ║
║                                 │                                                ║
║                    ┌────────────▼────────────┐                                   ║
║                    │  Response + Citations   │                                   ║
║                    │  • Answer text          │                                   ║
║                    │  • Source references    │                                   ║
║                    │  • Confidence level     │                                   ║
║                    │  • Suggested actions    │                                   ║
║                    └─────────────────────────┘                                   ║
╚══════════════════════════════════════════════════════════════════════════════════╝
```

---

## Knowledge Corpora

### Corpus 1 — Stadium Maps & Spatial Data

**Source documents:**
- PDF floor plans for all 16 venues (Level 0 through top level)
- AutoCAD/BIM exports converted to structured JSON (room labels, dimensions, adjacency graph)
- Google Maps Platform Indoor Map GeoJSON overlays
- Custom POI databases: gates (A–Z per venue), restrooms, food stands, first aid posts, AED locations, accessibility facilities, family zones, viewing areas

**Chunking strategy:**
```
Floor plan → Room/corridor extraction (Document AI Form Parser)
    ├── Each named space = 1 chunk
    ├── Chunk content: name, level, zone_id, coordinates, adjacent_spaces, facilities
    └── Metadata: venue_id, level, zone_type, accessibility: true/false

Example chunk:
{
  "chunk_id": "atl-l2-corridor-b",
  "venue_id": "atlanta_mercedes_benz",
  "content": "Level 2 Corridor B connects Gate C3 to Gate C5. 
               Width: 6m. Adjacent to: Concession Stand 14 (left, 15m), 
               Restroom Block R-7 (right, 8m), Escalator E-4 to Level 1 (end, 30m).
               Current crowd capacity: 200 people. Accessible: Yes.",
  "metadata": {
    "doc_type": "floor_plan",
    "venue": "atlanta_mercedes_benz",
    "level": 2,
    "zone_id": "L2_CORRIDOR_B",
    "accessibility": true,
    "last_updated": "2026-05-01"
  }
}
```

**Query examples this corpus handles:**
- "How do I get from Gate B to Section 114?"
- "Where is the nearest accessible restroom from my seat?"
- "Is there a family zone near Section 200?"
- "Where are the AED units on Level 3?"

---

### Corpus 2 — Emergency Procedures & SOPs

**Source documents:**
- Venue-specific emergency evacuation plans (PDF, per level, per zone)
- FIFA Stadium Safety Manual (2026 edition)
- Fire evacuation procedures (venue-specific)
- Medical emergency response SOPs
- Bomb threat protocols
- Severe weather procedures
- Power failure procedures
- Mass casualty incident protocols

**Chunking strategy:**
- Each procedure = 1 chunk per step sequence
- Metadata tags: `incident_type`, `zone_applicable`, `audience` (fan/staff/security/medical)
- Priority flag on life-safety critical chunks (prevents them from being filtered by relevance threshold)

**Example chunk:**
```
{
  "chunk_id": "dal-evac-fire-level2-west",
  "content": "FIRE EVACUATION — Level 2 West Stand, Dallas AT&T Stadium.
               Step 1: Proceed immediately to the nearest marked exit.
               From Sections 210-225: Use Exits W-4 or W-5 (green signs). 
               Do NOT use elevators.
               Step 2: Follow corridor to Ramp R-7 (orange handrail).
               Step 3: Exit onto West Plaza. Assembly Point: Parking Lot C, 
               marked with orange flags.
               Step 4: Report to Steward in orange vest at assembly point.",
  "metadata": {
    "doc_type": "emergency_procedure",
    "incident_type": "fire",
    "venue": "dallas_att",
    "zones": ["L2_WEST_210", "L2_WEST_225"],
    "audience": ["fan", "staff"],
    "last_reviewed": "2026-04-15",
    "safety_critical": true
  }
}
```

---

### Corpus 3 — Tournament Regulations & Schedule

**Source documents:**
- FIFA World Cup 2026 Tournament Regulations (official PDF)
- Full match schedule (all 104 matches, venues, kickoff times, time zones)
- Participating team profiles and squad lists
- VAR and technology rules
- Fan code of conduct
- Ticket terms and conditions
- Media regulations
- Anti-doping regulations

**Query examples:**
- "What time does the USA vs Mexico match start?"
- "How does the group stage ranking work if two teams are level on points?"
- "What items are banned from the stadium?"
- "Can I re-enter the stadium after leaving?"
- "How does VAR decide offside?"

---

### Corpus 4 — Venue Operations Manuals & FAQ

**Source documents:**
- Venue-specific fan guide (PDF, issued pre-tournament per venue)
- Lost property procedures
- Banned items policy
- Ticketing FAQ (digital ticket, resale, accessibility ticket upgrades)
- Media FAQ
- Volunteer handbook
- Staff operational manual
- Sponsor activation zone guide

**Multi-language:**
All FAQ documents available in 10 languages. Vertex AI Search indexes language as metadata, allowing retrieval of the correct language version based on the fan's detected language.

---

### Corpus 5 — Transportation Schedules

**Source documents:**
- Transit authority match-day service schedules (PDF/HTML per city)
- Official shuttle bus timetables and routes
- Park & ride locations and schedules
- Taxi/ride-share designated zones
- Bicycle parking locations
- Accessibility transport services
- Airport connection guides

**Dynamic update:** Transit schedules refreshed daily from transit agency APIs and PDFs. Any schedule change triggers a re-ingestion job via Cloud Scheduler.

---

### Corpus 6 — Medical SOPs

**Source documents:**
- FIFA Medical Emergency Action Plan 2026
- On-site first aid protocols
- AED usage guide
- Heat stroke and heat exhaustion protocols
- Crowd crush / compression asphyxia protocols
- Substance intoxication protocol
- Paediatric emergency protocols
- Diabetic emergency protocols
- Cardiac arrest protocol (CPR + AED)

**Access control:** Medical SOPs tagged with `audience: medical_staff`. Gemini checks Firebase Auth custom claims before retrieving this corpus — not accessible to fan-level ARIA queries to avoid amateur medical self-diagnosis.

---

### Corpus 7 — Food & Beverage Menus

**Source documents:**
- Concession stand menus per venue (CSV/JSON, updated weekly)
- Full ingredient and allergen lists
- Halal and Kosher certified items (tagged)
- Vegan and vegetarian options (tagged)
- Children's menu items (tagged)
- Dietary notes for each item
- Stand locations and operating hours
- Match-day special offers

**Query examples:**
- "Is there a halal food option near my seat?"
- "Does the burger at Stand 12 contain gluten?"
- "What vegetarian options are available at this venue?"
- "Where can I buy a kids meal near Section 104?"

---

### Corpus 8 — Accessibility Guide

**Source documents:**
- Venue accessibility maps (accessible entrances, lifts, viewing platforms, companion seating)
- Wheelchair routing guides per venue
- Sensory room locations and booking procedures
- Assisted listening device availability
- Sign language interpreter schedule
- Large print and braille materials availability
- Accessible toilet locations
- Accessible parking and drop-off zones
- Personal assistance services (stadium concierge for disabled fans)

---

## Document Ingestion Pipeline

```python
# Cloud Function: triggered by Cloud Storage upload event
# Source: gs://stadiumiq-rag-documents/{venue_id}/{corpus}/{filename}

import functions_framework
from google.cloud import documentai, storage
from google.cloud import discoveryengine_v1 as discoveryengine

@functions_framework.cloud_event
def ingest_rag_document(cloud_event):
    """Triggered when a new document is uploaded to the RAG source bucket."""
    
    data = cloud_event.data
    bucket_name = data["bucket"]
    file_path = data["name"]  
    # e.g. "atlanta_mercedes_benz/emergency_procedures/evacuation_plan_level2.pdf"
    
    parts = file_path.split("/")
    venue_id = parts[0]
    corpus_type = parts[1]
    filename = parts[2]
    
    # Step 1: Download file from Cloud Storage
    storage_client = storage.Client()
    blob = storage_client.bucket(bucket_name).blob(file_path)
    raw_bytes = blob.download_as_bytes()
    
    # Step 2: Parse with Document AI (handles PDFs, images, HTML)
    docai_client = documentai.DocumentProcessorServiceClient()
    processor_name = f"projects/stadiumiq/locations/us/processors/{CORPUS_PROCESSOR_MAP[corpus_type]}"
    
    raw_doc = documentai.RawDocument(content=raw_bytes, mime_type="application/pdf")
    request = documentai.ProcessRequest(name=processor_name, raw_document=raw_doc)
    result = docai_client.process_document(request=request)
    document_text = result.document.text
    
    # Step 3: Smart chunking (respect section boundaries from Document AI layout)
    chunks = smart_chunk(
        text=document_text,
        layout=result.document.pages,
        max_tokens=512,
        overlap_tokens=50,
        respect_headers=True       # Don't split across section headings
    )
    
    # Step 4: Enrich chunks with metadata
    enriched_chunks = [
        {
            "id": f"{venue_id}_{corpus_type}_{filename}_{i}",
            "content": chunk.text,
            "metadata": {
                "venue_id": venue_id,
                "corpus_type": corpus_type,
                "source_file": filename,
                "chunk_index": i,
                "language": detect_language(chunk.text),
                "last_updated": datetime.utcnow().isoformat(),
                "safety_critical": corpus_type in ["emergency_procedures", "medical_sops"]
            }
        }
        for i, chunk in enumerate(chunks)
    ]
    
    # Step 5: Upsert into Vertex AI Search data store
    search_client = discoveryengine.DocumentServiceClient()
    data_store = f"projects/stadiumiq/locations/global/collections/default/dataStores/{corpus_type}-store"
    
    for chunk in enriched_chunks:
        document = discoveryengine.Document(
            id=chunk["id"],
            json_data=json.dumps({"content": chunk["content"], **chunk["metadata"]}),
        )
        search_client.upsert_document(
            request=discoveryengine.UpsertDocumentRequest(
                parent=f"{data_store}/branches/default_branch",
                document=document
            )
        )
    
    print(f"Ingested {len(enriched_chunks)} chunks from {file_path} into {corpus_type} store.")
```

---

## Embedding Strategy

### Model
**`text-embedding-004`** (Google's latest text embedding model)
- 768-dimension output vectors
- Optimised for retrieval tasks (MTEB benchmark leader as of 2026)
- Multilingual: single model handles all 50+ languages
- Context window: 2,048 tokens per chunk

### Embedding Generation
```python
from vertexai.language_models import TextEmbeddingModel

model = TextEmbeddingModel.from_pretrained("text-embedding-004")

def embed_chunks(chunks: list[str]) -> list[list[float]]:
    """Batch embed chunks. Max 250 per API call."""
    embeddings = model.get_embeddings(
        texts=chunks,
        task_type="RETRIEVAL_DOCUMENT",   # Optimise for retrieval use case
        output_dimensionality=768
    )
    return [e.values for e in embeddings]

def embed_query(query: str) -> list[float]:
    """Embed a single query for retrieval."""
    embedding = model.get_embeddings(
        texts=[query],
        task_type="RETRIEVAL_QUERY"       # Different task type for query-side
    )
    return embedding[0].values
```

### Index Configuration (Vertex AI Vector Search)
```python
my_index = aiplatform.MatchingEngineIndex.create_tree_ah_index(
    display_name="stadiumiq-rag-index",
    contents_delta_uri="gs://stadiumiq-embeddings/",
    dimensions=768,
    approximate_neighbors_count=10,     # Return top-10, re-rank to top-5
    distance_measure_type="DOT_PRODUCT_DISTANCE",
    leaf_node_embedding_count=500,
    leaf_nodes_to_search_percent=7,     # Latency/recall trade-off
    index_update_method="STREAM_UPDATE" # Real-time index updates
)
```

---

## Retrieval Strategy

### Hybrid Retrieval (Dense + Sparse)

StadiumIQ uses **hybrid retrieval** combining:
1. **Dense vector search** (Vertex AI Vector Search) — semantic similarity, handles paraphrasing and multilingual queries
2. **Keyword search** (Vertex AI Search BM25) — exact match for gate numbers, section numbers, medical terms, legal clauses

Results merged using **Reciprocal Rank Fusion (RRF)**:

```python
def hybrid_retrieve(query: str, corpus: str, k: int = 5) -> list[Chunk]:
    """Hybrid retrieval combining dense vector and keyword search."""
    
    # Dense retrieval
    query_embedding = embed_query(query)
    dense_results = vector_search_index.find_neighbors(
        queries=[query_embedding],
        num_neighbors=20,
        filter=f"corpus_type = {corpus}"
    )
    
    # Keyword retrieval
    keyword_results = vertex_ai_search.search(
        query=query,
        data_store_id=f"{corpus}-store",
        page_size=20,
        query_expansion_spec=SearchRequest.QueryExpansionSpec(
            condition=SearchRequest.QueryExpansionSpec.Condition.AUTO
        )
    )
    
    # Reciprocal Rank Fusion
    scores = {}
    RRF_K = 60
    
    for rank, doc in enumerate(dense_results[0].neighbors):
        doc_id = doc.datapoint.datapoint_id
        scores[doc_id] = scores.get(doc_id, 0) + 1 / (RRF_K + rank + 1)
    
    for rank, doc in enumerate(keyword_results.results):
        doc_id = doc.document.id
        scores[doc_id] = scores.get(doc_id, 0) + 1 / (RRF_K + rank + 1)
    
    # Sort by combined score, return top-k
    top_k_ids = sorted(scores, key=scores.get, reverse=True)[:k]
    return [fetch_chunk(doc_id) for doc_id in top_k_ids]
```

### Corpus Routing

Before retrieval, the query intent is classified to route to the correct corpus (or multiple corpora):

```python
CORPUS_ROUTING_RULES = {
    "navigation":     ["stadium_maps"],
    "emergency":      ["emergency_procedures", "stadium_maps"],
    "medical":        ["medical_sops", "stadium_maps"],
    "food":           ["food_menus", "stadium_maps"],
    "transport":      ["transport_schedules"],
    "match_info":     ["tournament_regulations"],   # + live grounding
    "accessibility":  ["accessibility_guide", "stadium_maps"],
    "rules":          ["tournament_regulations"],
    "general":        ["venue_faq"],
}

def route_query(query: str, intent: str) -> list[str]:
    """Return list of corpora to search based on classified intent."""
    corpora = CORPUS_ROUTING_RULES.get(intent, ["venue_faq"])
    # Always include venue_id filter for venue-specific queries
    return corpora
```

---

## Live Context Injection

At query time, the retrieved document chunks are **augmented with real-time operational data** from Firestore. This is what separates StadiumIQ's RAG from a static document Q&A system:

```python
def build_grounded_prompt(
    user_query: str,
    retrieved_chunks: list[Chunk],
    fan_context: FanContext,
    venue_id: str
) -> str:
    
    # Fetch live state from Firestore (< 10ms, cached with 30s TTL)
    live_state = firestore.get_document(f"venues/{venue_id}/operational_state")
    
    prompt = f"""
RETRIEVED CONTEXT (use this to answer the question):
{''.join([f'[Source: {c.source}]\n{c.content}\n\n' for c in retrieved_chunks])}

LIVE VENUE STATUS (current conditions at {live_state['timestamp']}):
- Open gates: {', '.join(live_state['open_gates'])}
- Closed/restricted areas: {', '.join(live_state.get('closed_areas', ['None']))}
- Gate C queue: {live_state['gate_queues'].get('C', {}).get('wait_minutes', 0)} min wait
- Active incidents: {live_state.get('active_incident_count', 0)} (details withheld for privacy)
- Nearest restroom to fan zone: {live_state['zones'][fan_context.zone_id]['nearest_restroom']}
- Elevator L2-E3: {'Operational' if live_state['elevators']['L2-E3']['operational'] else '⚠️ OUT OF SERVICE'}
- Current match status: {live_state['match']['status']} — {live_state['match']['score']}

FAN CONTEXT:
- Name: {fan_context.display_name}
- Seat: Section {fan_context.section}, Row {fan_context.row}
- Current location (approx): {fan_context.zone_description}
- Dietary preferences: {fan_context.dietary_prefs}
- Accessibility needs: {fan_context.accessibility_needs}

CONVERSATION HISTORY (last 3 turns):
{format_history(fan_context.conversation_history[-6:])}

USER QUESTION: {user_query}

INSTRUCTIONS: Answer based on the retrieved context and live venue status above.
Cite your sources when giving directions or procedures. If information is not in
the context, say so — do not guess. Respond in {fan_context.language}.
"""
    return prompt
```

---

## Grounded Response with Citations

ARIA responses include inline citations when referencing retrieved documents, enabling operator auditability:

**Fan query:** *"How do I get to my seat from the South entrance?"*

**ARIA response (rendered in app):**
> Head through the South Entrance turnstiles at Gate S-2. From there, take the escalator on your right up to Level 2 — it's about 50 metres ahead. Follow the green signs for Sections 200–250. Your Section 214 will be on the left, about 80 metres along the concourse. The whole walk should take around 4 minutes.
>
> ℹ️ Note: Escalator E-3 (the shortcut) is currently out of service — the route above goes via Escalator E-4 which is fully operational.
>
> *Directions based on [Atlanta Mercedes-Benz Stadium — Level 2 Floor Plan, updated May 2026] and current facility status.*

The citation `[Atlanta Mercedes-Benz Stadium — Level 2 Floor Plan]` is a clickable reference in the app that shows the operator which document chunk was used — full auditability for incident reviews.

---

## RAG Quality Metrics

| Metric | Target | Measurement |
|---|---|---|
| Retrieval recall@5 | > 92% | Evaluated on 500-question golden set per venue |
| Answer faithfulness | > 95% | Gemini-as-judge: does answer match retrieved context? |
| Answer relevance | > 90% | Gemini-as-judge: does answer address the question? |
| Context precision | > 88% | Are retrieved chunks actually used in the answer? |
| Hallucination rate | < 2% | Human expert review of sampled responses |
| Emergency guidance accuracy | 100% | Manual review of all emergency procedure responses |
| Latency (retrieval + generation) | < 1.5s | P95 measured in Cloud Trace |

**Continuous evaluation:** After every match day, 200 ARIA conversations are sampled and evaluated automatically using Vertex AI Evaluation Service with Gemini-as-judge. Results feed the model and prompt improvement cycle.

---

## Document Freshness Management

| Corpus | Update Frequency | Trigger |
|---|---|---|
| Stadium maps | Per-tournament (one-time + incident updates) | Manual upload |
| Emergency procedures | Pre-tournament + any plan revision | Manual upload |
| Tournament schedule | Daily (in case of rescheduling) | Cloud Scheduler |
| Venue FAQ | Weekly | Cloud Scheduler |
| Food menus | Daily (menu changes) | Cloud Scheduler (venue API) |
| Transport schedules | Daily | Cloud Scheduler (transit API) |
| Medical SOPs | Pre-tournament (versioned) | Manual upload |
| Accessibility guide | Pre-tournament (one-time) | Manual upload |

All updates trigger the ingestion Cloud Function automatically via Cloud Storage event triggers. Re-ingestion is incremental — only changed documents are re-processed.

---

## RAG Architecture for the Vertex AI Agent Builder Integration

```python
# How each agent is configured with its RAG data stores in Agent Builder

from google.cloud import discoveryengine_v1beta as discoveryengine

def configure_agent_rag(agent_id: str, corpus_list: list[str]):
    """Attach Vertex AI Search data stores to an Agent Builder agent."""
    
    agent_client = discoveryengine.AgentServiceClient()
    
    tool_config = discoveryengine.Tool(
        name="rag_search",
        description="Search the knowledge base for venue information, procedures, and schedules.",
        retrieval=discoveryengine.Tool.Retrieval(
            vertex_ai_search=discoveryengine.Tool.Retrieval.VertexAISearch(
                data_store_specs=[
                    discoveryengine.Tool.Retrieval.VertexAISearch.DataStoreSpec(
                        data_store_id=f"projects/stadiumiq/locations/global/collections/default/dataStores/{corpus}",
                        filter=f"venue_id = {VENUE_ID}"   # Venue-scoped retrieval
                    )
                    for corpus in corpus_list
                ],
                max_extractive_answer_count=3,
                max_extractive_segment_count=5,
                query_expansion_spec=discoveryengine.SearchRequest.QueryExpansionSpec(
                    condition=discoveryengine.SearchRequest.QueryExpansionSpec.Condition.AUTO
                )
            )
        )
    )
    
    agent_client.update_agent(
        agent=discoveryengine.Agent(
            name=f"projects/stadiumiq/locations/global/agents/{agent_id}",
            tools=[tool_config]
        )
    )
```

---

*Next: [Section 7 — UI/UX Design](07_ui_ux_design.md)*
