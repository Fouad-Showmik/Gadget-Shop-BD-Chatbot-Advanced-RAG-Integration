from openai import OpenAI

from app.core.config import settings


class EmbeddingClient:

    def __init__(self):

        self.client = OpenAI(api_key=settings.openai_api_key)

    def embed_batch(self, texts):

        if not texts:
            return []

        response = self.client.embeddings.create(
            model=settings.embedding_model,
            dimensions=settings.embedding_dimensions,
            input=texts,
        )

        return [
            item.embedding
            for item in sorted(response.data, key=lambda item: item.index)
        ]

    def embed_query(self, text):

        if not text or not text.strip():
            raise ValueError("Query text cannot be empty.")

        response = self.client.embeddings.create(
            model=settings.embedding_model,
            dimensions=settings.embedding_dimensions,
            input=text,
        )

        return response.data[0].embedding


embedding_client = EmbeddingClient()
