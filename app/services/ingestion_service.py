import hashlib

from uuid import uuid5, NAMESPACE_URL

from qdrant_client import models

from app.core.config import settings

from app.clients.embedding_client import embedding_client
from app.clients.qdrant_client import vector_store

from app.services.pdf_extractor import extract_pdf_batches
from app.services.structural_chunker import StructuralChunker


class IngestionService:

    def __init__(self):

        self.chunker = StructuralChunker()

    def ingest_document(self, pdf_path, document, corpus_name, is_synthetic):

        # 1. Calculate SHA-256 of the original PDF.
        document_sha256 = hashlib.sha256(pdf_path.read_bytes()).hexdigest()

        # 2. Verify against the manifest.
        expected_hash = document.get("sha256")

        if not expected_hash:

            raise ValueError(f"SHA-256 missing from manifest: {pdf_path.name}")

        if document_sha256.lower() != expected_hash.strip().lower():

            raise ValueError(f"SHA-256 mismatch: {pdf_path.name}")

        # 3. Prepare document metadata.
        metadata = {
            "document_id": document["document_id"],
            "document_title": document["title"],
            "filename": document["filename"],
            "summary": document.get("summary", ""),
            "document_type": "POLICY",
            "document_version": "1.0",
            "corpus_name": corpus_name,
            "is_synthetic": is_synthetic,
            "document_sha256": document_sha256,
        }

        # 4. Extract PDF content in configured page batches.
        page_batches = extract_pdf_batches(str(pdf_path), settings.pdf_page_batch_size)

        # 5. Apply structural chunking.
        chunks = self.chunker.build_chunks(page_batches, metadata)

        if not chunks:

            raise ValueError(f"No extractable chunks: {pdf_path.name}")

        # 6. Check whether this document version
        # has already been completely indexed.
        existing_count = vector_store.version_count(
            metadata["document_id"], document_sha256
        )

        if existing_count == len(chunks):

            return {
                "status": "already_indexed",
                "document_id": metadata["document_id"],
                "total_chunks": len(chunks),
            }

        # 7. Prepare embedding input.
        texts = [chunk["text"] for chunk in chunks]

        points = []

        batch_size = settings.embedding_batch_size

        if batch_size <= 0:

            raise ValueError("Embedding batch size must be greater than zero.")

        # 8. Generate embeddings in batches.
        for start in range(0, len(chunks), batch_size):

            end = min(start + batch_size, len(chunks))

            batch_chunks = chunks[start:end]

            embeddings = embedding_client.embed_batch(texts[start:end])

            if len(embeddings) != len(batch_chunks):

                raise RuntimeError("Embedding count does not match chunk count.")

            for index, (chunk, embedding) in enumerate(
                zip(batch_chunks, embeddings), start=start
            ):

                # Deterministic point ID.
                point_id = str(
                    uuid5(
                        NAMESPACE_URL,
                        (f"{metadata['document_id']}:" f"{document_sha256}:{index}"),
                    )
                )

                payload = {
                    **chunk["metadata"],
                    "document_sha256": document_sha256,
                    "text": chunk["text"],
                }

                points.append(
                    models.PointStruct(
                        id=point_id, vector={"dense": embedding}, payload=payload
                    )
                )

        # 9. Upload points in batches of 100.
        upload_batch_size = 100

        for start in range(0, len(points), upload_batch_size):

            vector_store.upsert(points[start : start + upload_batch_size])

        # 10. Remove previous document versions
        # only after the new version is successfully uploaded.
        vector_store.delete_old_versions(metadata["document_id"], document_sha256)

        return {
            "status": "indexed",
            "document_id": metadata["document_id"],
            "document_title": metadata["document_title"],
            "total_chunks": len(chunks),
        }


ingestion_service = IngestionService()
