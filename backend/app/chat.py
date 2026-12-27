import traceback
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from app.dependencies import get_current_user
from agents.agent import run_genie_agent

router = APIRouter(prefix="/api", tags=["Genie Agent"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    thread_id: str | None = None


@router.post("/chat")
async def chat_with_genie(
    request: ChatRequest,
    authorization: str = Header(...),
    current_user=Depends(get_current_user),
):
    """Send a message to the authenticated Genie AI agent."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header.")

    user_token = authorization.split(" ", 1)[1].strip()
    if not user_token:
        raise HTTPException(status_code=401, detail="Bearer token is missing.")

    client_thread_id = request.thread_id or str(uuid4())
    internal_thread_id = f"user-{current_user.id}-{client_thread_id}"

    try:
        result = await run_genie_agent(
            message=request.message,
            user_token=user_token,
            thread_id=internal_thread_id,
            user_id=current_user.id,
        )
        return {
            "thread_id": client_thread_id,
            "reply": result["reply"],
            "tool_trace": result["tool_trace"],
            "pending_confirmation": result["pending_confirmation"],
            "usage": result.get("usage", {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            }),
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        root_error = exc
        while isinstance(root_error, BaseExceptionGroup) and root_error.exceptions:
            root_error = root_error.exceptions[0]
        print("\n========== GENIE AGENT ERROR ==========")
        print(f"Wrapper type: {type(exc).__name__}")
        print(f"Root cause: {type(root_error).__name__}: {root_error}")
        traceback.print_exception(type(exc), exc, exc.__traceback__, chain=True)
        print("=======================================\n")
        raise HTTPException(
            status_code=502,
            detail=f"Genie agent error: {type(root_error).__name__}: {str(root_error)}",
        )
