from qdrant_client import QdrantClient, models

from app.core.config import settings


class VectorStore:

    def __init__(self):

        self.client = QdrantClient(
            url=settings.qdrant_url, api_key=settings.qdrant_api_key, timeout=30
        )

        self.collection = settings.qdrant_collection

    #Create the Qdrant collection if it does not exist.
    #Configure dense vectors and required payload indexes.

    def ensure_collection(self):

        if not self.client.collection_exists(self.collection):

            self.client.create_collection(
                collection_name=self.collection,
                vectors_config={
                    "dense": models.VectorParams(
                        size=settings.embedding_dimensions,
                        distance=models.Distance.COSINE,
                    )
                },
            )

        # Retrieve existing payload indexes.
        info = self.client.get_collection(self.collection)

        existing = set((info.payload_schema or {}).keys())

        # Full-text index with BM25 scoring.
        if "text" not in existing:

            self.client.create_payload_index(
                collection_name=self.collection,
                field_name="text",
                field_schema=models.TextIndexParams(
                    type=models.TextIndexType.TEXT,
                    tokenizer=models.TokenizerType.WORD,
                    lowercase=True,
                    scoring=True,
                ),
                wait=True,
            )

            existing.add("text")

        # Keyword indexes for metadata filtering.
        for field in ("document_id", "document_sha256", "document_type"):

            if field not in existing:

                self.client.create_payload_index(
                    collection_name=self.collection,
                    field_name=field,
                    field_schema=models.PayloadSchemaType.KEYWORD,
                    wait=True,
                )

                existing.add(field)

    # Count chunks belonging to a particular document version.
    def version_count(self, document_id: str, document_sha256: str) -> int:

        result = self.client.count(
            collection_name=self.collection,
            count_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="document_id", match=models.MatchValue(value=document_id)
                    ),
                    models.FieldCondition(
                        key="document_sha256",
                        match=models.MatchValue(value=document_sha256),
                    ),
                ]
            ),
            exact=True,
        )

        return result.count

    #Insert or update document chunks in Qdrant.
    def upsert(self, points):

        self.client.upsert(collection_name=self.collection, points=points, wait=True)


    #Delete previously indexed versions of a document,
    #retaining the currently ingested version.
    def delete_old_versions(self, document_id: str, document_sha256: str):

        self.client.delete(
            collection_name=self.collection,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(value=document_id),
                        )
                    ],
                    must_not=[
                        models.FieldCondition(
                            key="document_sha256",
                            match=models.MatchValue(value=document_sha256),
                        )
                    ],
                )
            ),
            wait=True,
        )

    #Perform hybrid retrieval using:
    #1. Dense vector search (HNSW-managed by Qdrant).
    #2. BM25 full-text search.
    #3. Reciprocal Rank Fusion (RRF).
    def hybrid_search(self, query: str, query_embedding: list[float], limit: int):

        results = self.client.query_points(
            collection_name=self.collection,
            prefetch=[
                # Semantic retrieval using dense vectors.
                models.Prefetch(
                    query=query_embedding,
                    using="dense",
                    limit=settings.retrieval_candidates,
                ),
                # Keyword retrieval using BM25.
                models.Prefetch(
                    query=models.TextQuery(text=query),
                    using="text",
                    limit=settings.retrieval_candidates,
                ),
            ],
            # Combine both result rankings.
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=limit,
            with_payload=True,
        )

        return results.points

    #Close the Qdrant client connection.
    def close(self):
 
        self.client.close()


vector_store = VectorStore()
