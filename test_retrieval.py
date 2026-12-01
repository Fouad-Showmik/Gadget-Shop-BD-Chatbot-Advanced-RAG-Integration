
from app.services.retrieval_service import retrieval_service
from app.clients.qdrant_client import vector_store


TEST_QUERIES = [
    "Can I return a charger that is overheating?",
    "What is the return period for an unused smartphone?",
    "What happens if my laptop arrives damaged?",
    "How long does a refund take?",
    "Can I replace a defective gaming controller?"
]


def run_retrieval_tests():

    print("\nStarting retrieval tests...")
    print("=" * 70)

    print(
        "Cohere reranking configured:",
        "Yes" if retrieval_service.reranker else "No"
    )

    try:

        for query_number, query in enumerate(
            TEST_QUERIES,
            start=1
        ):

            print("\n" + "=" * 70)
            print(f"QUERY {query_number}: {query}")
            print("=" * 70)

            # Execute the complete retrieval pipeline.
            results = retrieval_service.retrieve(query)

            if not results:

                print("No relevant chunks retrieved.")
                continue

            print(f"Retrieved chunks: {len(results)}")

            for rank, chunk in enumerate(results, start=1):

                print("\n" + "-" * 60)

                print(f"RANK: {rank}")

                print(
                    "Document:",
                    chunk["document_title"]
                )

                print(
                    "Document ID:",
                    chunk["document_id"]
                )

                print(
                    "H1:",
                    chunk["section_h1"]
                )

                print(
                    "H2:",
                    chunk["section_h2"]
                )

                print(
                    "Pages:",
                    chunk["page_numbers"]
                )

                print(
                    "Qdrant RRF score (pre-reranking):",
                    chunk["score"]
                )

                print(
                    "Cohere relevance score (post-reranking):",
                    chunk.get("cohere_relevance_score")
                )

                print(
                    "Rerank rank:",
                    chunk.get("rerank_rank")
                )

                print(
                    "Synthetic document:",
                    chunk["is_synthetic"]
                )

                print("\nRetrieved content:")

                print(chunk["text"])

        print("\n" + "=" * 70)
        print("RETRIEVAL TESTING COMPLETED!")
        print("=" * 70)

    finally:

        vector_store.close()


if __name__ == "__main__":

    run_retrieval_tests()
