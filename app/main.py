import logging

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import chat

from app.clients.qdrant_client import vector_store
from app.clients.redis_client import redis_client

logging.basicConfig(level=logging.INFO)


BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):

    # Verify external dependencies.

    redis_client.ping()

    vector_store.ensure_collection()

    logging.info("Gadget Shop BD chatbot initialized.")

    yield

    vector_store.close()


app = FastAPI(
    title="Gadget Shop BD RAG Chatbot",
    description=(
        "Anonymous product-support chatbot "
        "with structural PDF chunking and hybrid RAG."
    ),
    lifespan=lifespan,
)


app.include_router(chat.router)


app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


@app.get("/")
def homepage():

    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/health")
def health():

    return {"status": "healthy", "application": "Gadget Shop BD"}


@app.head("/health", include_in_schema=False)
def health_head():

    return Response(status_code=200)