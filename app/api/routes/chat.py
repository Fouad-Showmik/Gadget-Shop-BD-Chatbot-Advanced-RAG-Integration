from fastapi import APIRouter, Request, Response, Depends, HTTPException

from fastapi.responses import StreamingResponse

from app.core.config import settings

from app.schemas.chat import ChatRequest

from app.services.session_store import session_store
from app.services.rate_limiter import rate_limiter
from app.services.chat_service import chat_service

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/session")
def initialize_session(request: Request, response: Response):

    token = request.cookies.get(settings.session_cookie_name)

    if token and session_store.validate_and_refresh(token):

        return {"status": "existing_session"}

    token = session_store.create_session()

    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_max_lifetime,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )

    return {"status": "created"}


def get_session(request: Request):

    token = request.cookies.get(settings.session_cookie_name)

    if not token:

        raise HTTPException(status_code=401, detail="Session missing.")

    if not session_store.validate_and_refresh(token):

        raise HTTPException(status_code=401, detail="Session expired.")

    return token


@router.post("/chat/stream")
def stream_chat(
    body: ChatRequest, request: Request, session_token: str = Depends(get_session)
):

    # Session rate limits.

    rate_limiter.check("session_minute", session_token, 10, 60)

    rate_limiter.check("session_day", session_token, 100, 86400)

    # Best-effort IP limit.
    # Configure trusted proxy handling on deployment.

    ip_address = request.client.host if request.client else "unknown"

    rate_limiter.check("ip_minute", ip_address, 40, 60)

    return StreamingResponse(
        chat_service.stream(session_token, body.message),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.delete("/chat/reset")
def reset_chat(session_token: str = Depends(get_session)):

    session_store.clear_messages(session_token)

    return {"status": "conversation_cleared"}
