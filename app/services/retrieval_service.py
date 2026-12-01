
import cohere

from app.core.config import settings
from app.clients.embedding_client import embedding_client
from app.clients.qdrant_client import vector_store


class RetrievalService:
    def __init__(self):
        self.reranker = None

        if settings.cohere_api_key:
            self.reranker = cohere.ClientV2(
                api_key=settings.cohere_api_key
            )

    def _retrieve_candidates(self, query):
        """Retrieve the initial hybrid search candidates from Qdrant."""

        query_embedding = embedding_client.embed_query(query)

        results = vector_store.hybrid_search(
            query=query,
            query_embedding=query_embedding,
            limit=settings.retrieval_candidates
        )

        chunks = []

        for rank, point in enumerate(results, start=1):
            payload = point.payload or {}

            chunks.append({
                "text": payload.get("text", ""),
                "document_id": payload.get("document_id"),
                "document_title": payload.get("document_title"),
                "section_h1": payload.get("section_h1"),
                "section_h2": payload.get("section_h2"),
                "page_numbers": payload.get("page_numbers", []),
                "is_synthetic": payload.get("is_synthetic", True),

                # Original Qdrant ranking information
                "score": point.score,
                "qdrant_rank": rank
            })

        return chunks


    def _rerank_candidates(self, query, chunks, top_n=None):
        if not chunks:
            return []

        if top_n is None:
            top_n = settings.final_context_chunks

        top_n = min(top_n, len(chunks))

        if not self.reranker:
            return chunks[:top_n]

        try:
            response = self.reranker.rerank(
                model=settings.cohere_rerank_model,
                query=query,
                documents=[chunk["text"] for chunk in chunks],
                top_n=top_n
            )

            reranked_chunks = []

            for rank, item in enumerate(response.results, start=1):
                chunk = chunks[item.index].copy()

                chunk["cohere_relevance_score"] = item.relevance_score
                chunk["rerank_rank"] = rank

                reranked_chunks.append(chunk)

            return reranked_chunks

        except Exception as exc:
            print(f"Cohere reranking failed: {exc}")
            print("Falling back to Qdrant ranking.")

            return chunks[:top_n]


    def retrieve(self, query):
        """Normal retrieval method used by the chatbot."""

        candidates = self._retrieve_candidates(query)

        return self._rerank_candidates(query, candidates)


    def retrieve_with_candidates(self, query):
        candidates = self._retrieve_candidates(query)

        # Diagnostic: request Cohere rankings for all candidates.
        reranked_all = self._rerank_candidates(
            query,
            candidates,
            top_n=len(candidates)
        )

        # Keep the normal chatbot context limit at five.
        final_chunks = reranked_all[:settings.final_context_chunks]

        return {
            "candidates": candidates,
            "reranked_all": reranked_all,
            "reranked": final_chunks
        }



retrieval_service = RetrievalService()
