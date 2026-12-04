# StadiumIQ — RAG Workflow

Full RAG pipeline design is documented in `docs/06_rag_architecture.md`.  
This file contains the **operational runbook** for managing the RAG corpus.

---

## Ingestion Workflow

### Adding a new document

```bash
# Upload to the correct GCS path:
# gs://stadiumiq-rag-documents/{venue_id}/{corpus_type}/{filename}

gsutil cp venue_faq_dallas.pdf \
  gs://stadiumiq-rag-documents/dallas_att/venue_faq/venue_faq_dallas.pdf

# Cloud Storage trigger fires automatically →
# → Cloud Function: ingest_rag_document()
# → Document AI: parse PDF → extract text
# → Chunker: 512-token chunks with 50-token overlap
# → Vertex AI Search: upsert chunks into corpus data store
# → Takes ~30-60 seconds for a 20-page PDF
```

### Manual ingestion (dev/testing)

```bash
cd backend
python -m app.rag.ingestion   # Seeds demo data for development
```

### Updating existing documents

Re-upload the file to the same GCS path. The ingestion Cloud Function
upserts by chunk_id (which includes the filename), so updated content
replaces stale chunks automatically.

---

## Corpus Routing Logic

```
Query intent → corpus list
──────────────────────────
navigation     → [stadium_maps]
emergency      → [emergency_procedures, stadium_maps]
medical        → [medical_sops, emergency_procedures]
food           → [food_menus, stadium_maps]
transport      → [transport_schedules]
match_info     → [tournament_regulations]
accessibility  → [accessibility_guide, stadium_maps]
rules          → [tournament_regulations]
parking        → [venue_faq, stadium_maps]
general        → [venue_faq]
```

Intent is classified by `app.rag.retrieval.classify_intent()` using
keyword matching. Replace with Vertex AI NLP classifier for production.

---

## Retrieval Quality Targets

| Metric | Target | Measurement |
|---|---|---|
| Recall@5 | > 92% | 500-question golden test set per venue |
| Answer faithfulness | > 95% | Gemini-as-judge evaluation |
| Answer relevance | > 90% | Gemini-as-judge evaluation |
| Hallucination rate | < 2% | Human expert review on sampled responses |
| Emergency guidance accuracy | 100% | Manual review of all emergency query responses |
| Retrieval latency (P95) | < 200ms | Cloud Trace |

---

## Corpus Freshness Schedule

| Corpus | Source | Update Frequency | Method |
|---|---|---|---|
| `stadium_maps` | Venue management system | Pre-tournament, on change | Manual upload |
| `emergency_procedures` | Safety team | Pre-tournament, on revision | Manual upload |
| `tournament_regulations` | FIFA official | Daily (schedule changes) | Cloud Scheduler |
| `venue_faq` | Venue operations | Weekly | Cloud Scheduler |
| `food_menus` | Concession vendor API | Daily | Cloud Scheduler |
| `transport_schedules` | Transit authority APIs | Daily | Cloud Scheduler |
| `medical_sops` | Medical team | Pre-tournament | Manual upload |
| `accessibility_guide` | Venue accessibility team | Pre-tournament | Manual upload |
