
import uuid
import hashlib

from qdrant_client import models

from app.core.config import settings
from app.clients.qdrant_client import vector_store


def run_test():

    test_id = uuid.uuid4().hex

    document_id = f"TEST-{test_id}"

    current_sha256 = hashlib.sha256(
        f"current-{test_id}".encode()
    ).hexdigest()

    old_sha256 = hashlib.sha256(
        f"old-{test_id}".encode()
    ).hexdigest()

    current_point_id = str(uuid.uuid4())
    old_point_id = str(uuid.uuid4())

    # Unique keyword to test BM25 retrieval.
    unique_term = f"qdranttest{test_id[:12]}"

    query = unique_term

    # Create a non-zero test vector.
    test_vector = [0.0] * settings.embedding_dimensions
    test_vector[0] = 1.0

    print("\nStarting Qdrant Cloud tests...")
    print("=" * 55)

    try:

        # ------------------------------------------------
        # 1. Test connection
        # ------------------------------------------------

        print("\n1. Testing Qdrant connection...")

        server_info = vector_store.client.info()

        print("Connection successful!")
        print("Qdrant server version:", server_info.version)

        # ------------------------------------------------
        # 2. Ensure collection exists
        # ------------------------------------------------

        print("\n2. Checking collection...")

        vector_store.ensure_collection()

        info = vector_store.client.get_collection(
            vector_store.collection
        )

        print("Collection:", vector_store.collection)
        print("Status:", info.status)

        # ------------------------------------------------
        # 3. Verify payload indexes
        # ------------------------------------------------

        print("\n3. Checking payload indexes...")

        expected_indexes = {
            "text",
            "document_id",
            "document_sha256",
            "document_type"
        }

        actual_indexes = set(
            (info.payload_schema or {}).keys()
        )

        missing_indexes = (
            expected_indexes - actual_indexes
        )

        if missing_indexes:

            raise AssertionError(
                f"Missing payload indexes: {missing_indexes}"
            )

        print("All required payload indexes exist!")

        for field in expected_indexes:
            print(f"  - {field}: available")

        # ------------------------------------------------
        # 4. Insert a test vector
        # ------------------------------------------------

        print("\n4. Testing vector insertion...")

        current_text = (
            f"{unique_term} USB-C charger overheating "
            "electrical damage and defective product policy."
        )

        current_payload = {
            "document_id": document_id,
            "document_sha256": current_sha256,
            "document_title": "Qdrant Test Document",
            "filename": "qdrant_test.pdf",
            "document_type": "TEST",
            "section_h1": "Test Policy",
            "section_h2": "Test Keyword Retrieval",
            "page_numbers": [1],
            "is_synthetic": True,
            "text": current_text
        }

        current_point = models.PointStruct(
            id=current_point_id,
            vector={
                "dense": test_vector
            },
            payload=current_payload
        )

        vector_store.upsert([current_point])

        print("Test vector inserted successfully!")

        # ------------------------------------------------
        # 5. Test SHA-256 version counting
        # ------------------------------------------------

        print("\n5. Testing document version counting...")

        current_count = vector_store.version_count(
            document_id,
            current_sha256
        )

        print("Current version count:", current_count)

        if current_count != 1:

            raise AssertionError(
                "Document version count is incorrect."
            )

        print("SHA-256 version counting successful!")

        # ------------------------------------------------
        # 6. Test hybrid search
        # ------------------------------------------------

        print("\n6. Testing hybrid search...")

        results = vector_store.hybrid_search(
            query=query,
            query_embedding=test_vector,
            limit=10
        )

        print("Retrieved results:", len(results))

        matching_results = [
            point
            for point in results
            if point.id == current_point_id
        ]

        if not matching_results:

            raise AssertionError(
                "Test document was not found in hybrid search."
            )

        print("Hybrid search successful!")
        print("Matching document:", matching_results[0].payload["document_title"])
        print("RRF score:", matching_results[0].score)

        # ------------------------------------------------
        # 7. Insert an older version
        # ------------------------------------------------

        print("\n7. Testing old-version deletion...")

        old_point = models.PointStruct(
            id=old_point_id,
            vector={
                "dense": test_vector
            },
            payload={
                **current_payload,
                "document_sha256": old_sha256,
                "text": "Previous version of the test document."
            }
        )

        vector_store.upsert([old_point])

        old_count = vector_store.version_count(
            document_id,
            old_sha256
        )

        if old_count != 1:

            raise AssertionError(
                "Old test version was not inserted."
            )

        # Delete all versions except the current one.
        vector_store.delete_old_versions(
            document_id,
            current_sha256
        )

        remaining_current = vector_store.version_count(
            document_id,
            current_sha256
        )

        remaining_old = vector_store.version_count(
            document_id,
            old_sha256
        )

        if remaining_current != 1 or remaining_old != 0:

            raise AssertionError(
                "Old-version deletion failed."
            )

        print("Old version deleted successfully!")
        print("Current version retained successfully!")

        print("\n" + "=" * 55)
        print("ALL QDRANT TESTS PASSED!")
        print("=" * 55)

    finally:

        # ------------------------------------------------
        # 8. Clean up test records
        # ------------------------------------------------

        print("\nCleaning up test records...")

        try:

            if vector_store.client.collection_exists(
                vector_store.collection
            ):

                vector_store.client.delete(

                    collection_name=vector_store.collection,

                    points_selector=models.FilterSelector(

                        filter=models.Filter(
                            must=[
                                models.FieldCondition(
                                    key="document_id",
                                    match=models.MatchValue(
                                        value=document_id
                                    )
                                )
                            ]
                        )
                    ),

                    wait=True
                )

                print("Test records removed.")

        finally:

            vector_store.close()


if __name__ == "__main__":

    run_test()
