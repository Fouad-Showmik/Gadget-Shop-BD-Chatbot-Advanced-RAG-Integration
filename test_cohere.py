import os

import cohere

from dotenv import load_dotenv


load_dotenv()

api_key = os.getenv("COHERE_API_KEY")

model = os.getenv(
    "COHERE_RERANK_MODEL",
    "rerank-v5.0-fast"
)

if not api_key:
    raise ValueError("COHERE_API_KEY is missing.")


client = cohere.ClientV2(
    api_key=api_key
)


query = "What is the return period for unused accessories?"


documents = [

    """
    A standard accessory may qualify for change-of-mind
    return when unused, complete, and in original
    condition within the sample 7-day window.
    """,

    """
    Suspect electrical items must be isolated
    and referred for safety review.
    """,

    """
    A verified defect or listing mismatch proceeds
    to replacement, repair where applicable, or refund.
    """

]


try:

    print("Testing Cohere Reranking...")

    response = client.rerank(
        model=model,
        query=query,
        documents=documents,
        top_n=3
    )

    print("\nReranking successful!")

    for result in response.results:

        print(
            f"\nRank: {result.index}"
            f"\nScore: {result.relevance_score}"
            f"\nDocument: {documents[result.index]}"
        )

except Exception as error:

    print("Reranking failed:", error)