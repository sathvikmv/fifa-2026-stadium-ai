"""
StadiumIQ — RAG Document Ingestion Pipeline
Uploads, parses, chunks, and indexes documents into Vertex AI Search.
Triggered by Cloud Storage object-finalised events in production.
Can also be run manually for initial corpus setup.
"""
from __future__ import annotations

import json
import logging
import mimetypes
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from google.cloud import discoveryengine_v1 as discoveryengine
from google.cloud import storage
from google.cloud import documentai_v1 as documentai

from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class DocumentChunk:
    chunk_id: str
    content: str
    venue_id: str
    corpus_type: str
    source_file: str
    chunk_index: int
    language: str = "en"
    safety_critical: bool = False
    metadata: dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class RAGIngestionPipeline:
    """
    Full ingestion pipeline:
    Cloud Storage → Document AI (PDF parse) → Chunker → Vertex AI Search index
    """

    def __init__(self):
        self._storage = storage.Client(project=settings.google_cloud_project)
        self._docai = documentai.DocumentProcessorServiceClient()
        self._search = discoveryengine.DocumentServiceClient()

    def ingest_from_gcs(self, gcs_path: str) -> int:
        """
        Ingest a single file from Cloud Storage.
        gcs_path format: gs://bucket/venue_id/corpus_type/filename.pdf

        Returns number of chunks indexed.
        """
        # Parse GCS path
        path = gcs_path.replace("gs://", "")
        bucket_name, blob_path = path.split("/", 1)
        parts = blob_path.split("/")

        if len(parts) < 3:
            log.error("Invalid GCS path format: %s", gcs_path)
            return 0

        venue_id, corpus_type, filename = parts[0], parts[1], parts[2]

        log.info("Ingesting: venue=%s corpus=%s file=%s", venue_id, corpus_type, filename)

        # Download raw bytes
        bucket = self._storage.bucket(bucket_name)
        blob = bucket.blob(blob_path)
        raw_bytes = blob.download_as_bytes()
        mime_type = mimetypes.guess_type(filename)[0] or "application/pdf"

        # Parse document with Document AI
        text = self._parse_document(raw_bytes, mime_type)

        # Chunk the text
        chunks = list(self._chunk_text(
            text=text,
            venue_id=venue_id,
            corpus_type=corpus_type,
            source_file=filename,
            chunk_size=512,
            overlap=50,
        ))

        # Index into Vertex AI Search
        indexed = self._index_chunks(chunks, corpus_type)
        log.info("Indexed %d chunks from %s", indexed, gcs_path)
        return indexed

    def ingest_from_text(
        self,
        text: str,
        venue_id: str,
        corpus_type: str,
        source_name: str,
        safety_critical: bool = False,
    ) -> int:
        """Directly ingest text content (useful for menus, schedules, FAQ pages)."""
        chunks = list(self._chunk_text(
            text=text,
            venue_id=venue_id,
            corpus_type=corpus_type,
            source_file=source_name,
            safety_critical=safety_critical,
        ))
        return self._index_chunks(chunks, corpus_type)

    # ── Document AI parsing ───────────────────────────────────────────────────

    def _parse_document(self, raw_bytes: bytes, mime_type: str) -> str:
        """Use Document AI to extract clean text from PDFs, images, HTML."""
        try:
            processor_name = (
                f"projects/{settings.google_cloud_project}"
                f"/locations/us"
                f"/processors/stadiumiq-ocr-processor"  # Configure in GCP console
            )
            request = documentai.ProcessRequest(
                name=processor_name,
                raw_document=documentai.RawDocument(
                    content=raw_bytes,
                    mime_type=mime_type,
                ),
            )
            result = self._docai.process_document(request=request)
            return result.document.text

        except Exception as exc:
            log.warning("Document AI parsing failed: %s — using raw bytes as text", exc)
            try:
                return raw_bytes.decode("utf-8", errors="replace")
            except Exception:
                return ""

    # ── Text chunking ─────────────────────────────────────────────────────────

    def _chunk_text(
        self,
        text: str,
        venue_id: str,
        corpus_type: str,
        source_file: str,
        chunk_size: int = 512,
        overlap: int = 50,
        safety_critical: bool = False,
    ) -> Iterator[DocumentChunk]:
        """
        Split text into overlapping chunks respecting sentence boundaries.
        chunk_size and overlap are in approximate word counts.
        """
        if not text.strip():
            return

        # Split into sentences (simple heuristic)
        import re
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())

        current_chunk: list[str] = []
        current_words = 0
        chunk_index = 0

        for sentence in sentences:
            words = sentence.split()
            sentence_words = len(words)

            # If adding this sentence exceeds chunk_size, emit current chunk
            if current_words + sentence_words > chunk_size and current_chunk:
                chunk_text = " ".join(current_chunk)
                if chunk_text.strip():
                    yield DocumentChunk(
                        chunk_id=f"{venue_id}_{corpus_type}_{source_file}_{chunk_index:04d}",
                        content=chunk_text,
                        venue_id=venue_id,
                        corpus_type=corpus_type,
                        source_file=source_file,
                        chunk_index=chunk_index,
                        safety_critical=safety_critical or corpus_type in (
                            "emergency_procedures", "medical_sops"
                        ),
                    )
                    chunk_index += 1

                # Keep overlap words from end of current chunk
                overlap_words = " ".join(current_chunk).split()[-overlap:]
                current_chunk = overlap_words
                current_words = len(overlap_words)

            current_chunk.append(sentence)
            current_words += sentence_words

        # Emit final chunk
        if current_chunk:
            chunk_text = " ".join(current_chunk)
            if chunk_text.strip():
                yield DocumentChunk(
                    chunk_id=f"{venue_id}_{corpus_type}_{source_file}_{chunk_index:04d}",
                    content=chunk_text,
                    venue_id=venue_id,
                    corpus_type=corpus_type,
                    source_file=source_file,
                    chunk_index=chunk_index,
                    safety_critical=safety_critical,
                )

    # ── Vertex AI Search indexing ─────────────────────────────────────────────

    def _index_chunks(self, chunks: list[DocumentChunk], corpus_type: str) -> int:
        """Upsert chunks into the Vertex AI Search data store."""
        data_store_id = settings.data_store_map.get(corpus_type)
        if not data_store_id:
            log.error("No data store ID for corpus: %s", corpus_type)
            return 0

        parent = (
            f"projects/{settings.google_cloud_project}"
            f"/locations/{settings.vertex_search_location}"
            f"/collections/{settings.vertex_search_collection}"
            f"/dataStores/{data_store_id}"
            f"/branches/default_branch"
        )

        indexed = 0
        batch_size = 50  # Vertex AI Search max batch = 100 documents

        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            documents = []

            for chunk in batch:
                doc_data = {
                    "content": chunk.content,
                    "venue_id": chunk.venue_id,
                    "corpus_type": chunk.corpus_type,
                    "source_file": chunk.source_file,
                    "chunk_index": chunk.chunk_index,
                    "language": chunk.language,
                    "safety_critical": chunk.safety_critical,
                }
                documents.append(
                    discoveryengine.Document(
                        id=chunk.chunk_id,
                        json_data=json.dumps(doc_data),
                    )
                )

            try:
                for doc in documents:
                    self._search.upsert_document(
                        request=discoveryengine.UpsertDocumentRequest(
                            parent=parent,
                            document=doc,
                        )
                    )
                indexed += len(batch)
                log.debug("Indexed batch of %d chunks into %s", len(batch), corpus_type)
            except Exception as exc:
                log.error("Failed to index batch: %s", exc)

        return indexed


# ── CLI entry point ────────────────────────────────────────────────────────────

def ingest_demo_data(venue_id: str = "demo_stadium") -> None:
    """
    Ingest demo knowledge base content for development/testing.
    Run: python -m app.rag.ingestion
    """
    pipeline = RAGIngestionPipeline()

    demo_content = {
        "venue_faq": """
FIFA World Cup 2026 Fan Guide — Demo Stadium

RE-ENTRY POLICY
Re-entry is NOT permitted once you exit through the turnstiles.

BANNED ITEMS
The following items are not permitted: weapons of any kind, alcohol purchased outside
the stadium, professional camera equipment with detachable lenses, drones, fireworks,
laser pointers, vuvuzelas, and any item that could be used as a projectile.

LOST PROPERTY
Lost property desk is located at Gate A, Level 1. Open from 2 hours before kickoff
until 1 hour after full-time.

SMOKING POLICY
Smoking and vaping are only permitted in designated smoking areas located outside
the stadium perimeter. No smoking anywhere inside the stadium.

TICKET POLICY
Tickets are non-transferable and must match the registered holder's name and ID.
Digital tickets only — print-at-home tickets not accepted.
""",
        "tournament_regulations": """
FIFA World Cup 2026 Tournament Regulations

FORMAT
The tournament features 48 teams competing in 104 matches across 32 days.
16 venues across USA, Canada, and Mexico.

GROUP STAGE
48 teams divided into 12 groups of 4.
Top 2 teams from each group advance, plus 8 best third-placed teams.
3 points for a win, 1 for a draw, 0 for a loss.
Tiebreakers: points, goal difference, goals scored, head-to-head, fair play.

VAR (VIDEO ASSISTANT REFEREE)
VAR reviews four match-changing situations:
1. Goals and offences leading to a goal
2. Penalty decisions
3. Direct red card incidents
4. Mistaken identity

MATCH DURATION
Standard: 45 minutes each half, 15-minute halftime break.
Extra time (knockout rounds): 2 × 15 minutes if level after 90 minutes.
Penalty shootout if level after extra time.
""",
    }

    total = 0
    for corpus_type, content in demo_content.items():
        count = pipeline.ingest_from_text(
            text=content,
            venue_id=venue_id,
            corpus_type=corpus_type,
            source_name=f"demo_{corpus_type}.txt",
        )
        total += count
        print(f"Indexed {count} chunks into {corpus_type}")

    print(f"\nTotal chunks indexed: {total}")


if __name__ == "__main__":
    ingest_demo_data()
