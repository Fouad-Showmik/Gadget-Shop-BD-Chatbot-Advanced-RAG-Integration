import json

from app.core.config import settings

from app.services.ingestion_service import ingestion_service
from app.clients.qdrant_client import vector_store


def main():

    manifest_path = settings.manifest_file

    if not manifest_path.exists():

        raise FileNotFoundError("Document manifest not found.")

    manifest_content = manifest_path.read_text(
    encoding="utf-8-sig"
    )

    if not manifest_content.strip():

        raise ValueError(
            f"Manifest file is empty: {manifest_path.resolve()}"
        )

    try:

        manifest = json.loads(manifest_content)

    except json.JSONDecodeError as exc:

        raise ValueError(
            f"Invalid JSON in manifest: "
            f"line {exc.lineno}, column {exc.colno}"
        ) from exc

    documents = manifest.get("documents", [])

    if not documents:

        raise ValueError("No documents found in the manifest.")

    corpus_name = manifest.get("corpus_name", "Gadget Shop Policy Corpus")

    is_synthetic = "synthetic" in corpus_name.lower()

    indexed = 0
    already_indexed = 0
    missing = 0
    failed = 0

    try:

        # Initialize Qdrant collection and indexes.
        vector_store.ensure_collection()

        for document in documents:

            pdf_path = settings.documents_dir / document["filename"]

            print(f"\nProcessing: {document['filename']}")

            if not pdf_path.exists():

                print("MISSING: PDF not found.")

                missing += 1

                continue

            try:

                result = ingestion_service.ingest_document(
                    pdf_path=pdf_path,
                    document=document,
                    corpus_name=corpus_name,
                    is_synthetic=is_synthetic,
                )

                print(result)

                if result["status"] == "indexed":

                    indexed += 1

                elif result["status"] == "already_indexed":

                    already_indexed += 1

            except Exception as exc:

                print(f"FAILED: {document['document_id']} - {exc}")

                failed += 1

        print("\n========== INGESTION REPORT ==========")

        print(f"Total documents: {len(documents)}")
        print(f"Newly indexed: {indexed}")
        print(f"Already indexed: {already_indexed}")
        print(f"Missing: {missing}")
        print(f"Failed: {failed}")

    finally:

        vector_store.close()


if __name__ == "__main__":

    main()
