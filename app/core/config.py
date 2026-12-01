from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):

    # OpenAI
    openai_api_key: str
    openai_model: str = "gpt-4.1-mini"

    # Embeddings
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536

    # Qdrant Cloud
    qdrant_url: str
    qdrant_api_key: str
    qdrant_collection: str = "gadget_shop_knowledge"

    # Upstash Redis
    upstash_redis_rest_url: str
    upstash_redis_rest_token: str

    # Cohere Reranking
    cohere_api_key: str | None = None
    cohere_rerank_model: str = "rerank-v5.0-fast"

    # Anonymous Session
    session_cookie_name: str = "gadget_shop_session"
    session_idle_ttl: int = 7200
    session_max_lifetime: int = 86400
    session_cookie_secure: bool = False
    max_history_messages: int = 12

    # Document Processing
    documents_dir: Path = Path("data/documents")
    manifest_file: Path = Path("data/documents/manifest.json")

    pdf_page_batch_size: int = 10
    embedding_batch_size: int = 64
    max_chunk_tokens: int = 1200
    token_fallback_overlap: int = 50

    # Retrieval
    retrieval_candidates: int = 20
    final_context_chunks: int = 5


    # System Prompt
    system_prompt_path: Path = (
        PROJECT_ROOT / "prompts" / "gadget_shop.md"
    )

    @property
    def system_prompt(self) -> str:
        if not self.system_prompt_path.is_file():
            raise FileNotFoundError(
                f"System prompt not found: {self.system_prompt_path}"
            )

        return self.system_prompt_path.read_text(
            encoding="utf-8"
        ).strip()

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

settings = Settings()