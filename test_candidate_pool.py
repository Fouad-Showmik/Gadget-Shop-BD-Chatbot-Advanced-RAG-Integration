
import sys

from app.core.config import settings
from app.clients.qdrant_client import vector_store
from app.services.retrieval_service import retrieval_service


# Ensure UTF-8 output when printing or redirecting Unicode text.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(
        encoding="utf-8",
        errors="replace"
    )


TEST_QUERIES = [
    "Can I return a charger that is overheating?",
    "What is the return period for an unused smartphone?",
    "What happens if my laptop arrives damaged?",
    "How long does a refund take?",
    "The courier delivered my laptop in a damaged box, and the laptop screen is cracked. What should I do?",
]


def print_chunk(chunk, stage, rank):
    print("\n" + "-" * 70)
    print(f"{stage}: {rank}")

    print(f"Document: {chunk['document_title']}")
    print(f"Document ID: {chunk['document_id']}")
    print(f"H1: {chunk.get('section_h1')}")
    print(f"H2: {chunk.get('section_h2')}")
    print(f"Pages: {chunk.get('page_numbers')}")

    score = chunk.get("score")

    if score is not None:
        print(f"Qdrant RRF score: {score:.6f}")

    if chunk.get("qdrant_rank") is not None:
        print(f"Original Qdrant rank: {chunk['qdrant_rank']}")

    cohere_score = chunk.get("cohere_relevance_score")

    if cohere_score is not None:
        print(f"Cohere relevance score: {cohere_score:.6f}")

    rerank_rank = chunk.get("rerank_rank")

    if rerank_rank is not None:
        print(f"Cohere rerank rank: {rerank_rank}")
    else:
        print("Cohere rerank rank: Not reranked yet")

    print(f"Synthetic document: {chunk['is_synthetic']}")

    print("\nContent:")
    print(chunk["text"])


def run_tests():
    cohere_enabled = bool(settings.cohere_api_key)

    print("=" * 75)
    print("QDRANT CANDIDATE POOL EVALUATION")
    print("=" * 75)

    print(f"Configured Qdrant candidates: {settings.retrieval_candidates}")
    print(f"Final context chunks: {settings.final_context_chunks}")
    print(
        f"Cohere reranking: "
        f"{'Enabled' if cohere_enabled else 'Disabled'}"
    )

    for query_number, query in enumerate(TEST_QUERIES, start=1):

        print("\n\n" + "=" * 75)
        print(f"QUERY {query_number}: {query}")
        print("=" * 75)

        result = retrieval_service.retrieve_with_candidates(query)

        candidates = result["candidates"]
        reranked_all = result["reranked_all"]
        final_chunks = result["reranked"]

        # Stage 1: Initial Qdrant candidates
        print("\n")
        print("#" * 75)
        print("STAGE 1: INITIAL QDRANT CANDIDATES")
        print("#" * 75)

        print(f"Total candidates retrieved: {len(candidates)}")

        for index, chunk in enumerate(candidates, start=1):
            rank = chunk.get("qdrant_rank", index)

            print_chunk(
                chunk,
                "QDRANT CANDIDATE",
                rank
            )

        # Stage 2: Cohere results or unchanged Qdrant order
        print("\n")
        print("#" * 75)

        if cohere_enabled:
            print("STAGE 2: ALL COHERE RERANKED CANDIDATES")
            stage_label = "COHERE RERANK"
        else:
            print("STAGE 2: QDRANT CANDIDATES (ORIGINAL ORDER)")
            stage_label = "QDRANT-ONLY ORDER"

        print("#" * 75)
        print(f"Total candidates: {len(reranked_all)}")

        for index, chunk in enumerate(reranked_all, start=1):
            rank = chunk.get(
                "rerank_rank",
                chunk.get("qdrant_rank", index)
            )

            print_chunk(
                chunk,
                stage_label,
                rank
            )

        # Stage 3: Final context sent to the LLM
        print("\n")
        print("#" * 75)
        print("STAGE 3: FINAL CONTEXT SENT TO THE LLM")
        print("#" * 75)

        print(f"Total final chunks: {len(final_chunks)}")

        for index, chunk in enumerate(final_chunks, start=1):
            rank = chunk.get(
                "rerank_rank",
                chunk.get("qdrant_rank", index)
            )

            print_chunk(
                chunk,
                "FINAL CONTEXT",
                rank
            )


if __name__ == "__main__":
    try:
        run_tests()
    finally:
        vector_store.close()

    print("\n\nCANDIDATE POOL TESTING COMPLETED!")
