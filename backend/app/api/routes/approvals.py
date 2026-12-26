from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.models.schemas import HumanApprovalRecord, HumanApprovalRequest
from app.repositories.json_store import JsonStore
from app.services.approval_service import submit_human_approval

router = APIRouter(prefix="/api/disputes", tags=["approvals"])


@router.post("/{dispute_id}/approve", response_model=HumanApprovalRecord)
def approve_or_decide_dispute(
    dispute_id: str,
    payload: HumanApprovalRequest,
) -> HumanApprovalRecord:
    store = JsonStore()
    try:
        return submit_human_approval(store, dispute_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
