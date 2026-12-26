from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.models.schemas import AssistantChatRequest, AssistantChatResponse
from app.repositories.json_store import JsonStore
from app.services.assistant_service import ask_case_assistant

router = APIRouter(prefix="/api/disputes", tags=["assistant"])


@router.post("/{dispute_id}/assistant/chat", response_model=AssistantChatResponse)
def chat_with_case_assistant(
    dispute_id: str,
    request: AssistantChatRequest,
) -> AssistantChatResponse:
    store = JsonStore()
    if not store.get_dispute(dispute_id):
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id} not found")

    try:
        return ask_case_assistant(store, dispute_id, request)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Assistant error: {exc}")
