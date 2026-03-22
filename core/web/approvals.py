from typing import Dict, Any, List, Optional
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_approvals_routes(app: FastAPI, hub: ManagerHub):
    @app.get("/approvals")
    async def list_approvals(
        status: Optional[str] = None, task_id: Optional[str] = None
    ):
        """List approval requests."""
        try:
            approvals = hub.approvals.list(status=status, task_id=task_id)
            return {"ok": True, "approvals": [a.to_dict() for a in approvals]}
        except Exception as e:
            logger.error(f"Web: Failed to list approvals: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/approvals/{approval_id}")
    async def get_approval(approval_id: str):
        """Get a specific approval request."""
        approval = hub.approvals.get(approval_id)
        if not approval:
            raise HTTPException(status_code=404, detail="Approval not found")
        return {"ok": True, "approval": approval.to_dict()}

    @app.post("/approvals/request")
    async def request_approval(request: Request):
        """Request an approval gate for a task."""
        try:
            body = await request.json()
            task_id = body.get("task_id")
            gate = body.get("gate") or "claim"
            requested_by = body.get("requested_by", "web")
            targets = body.get("targets") or []
            metadata = body.get("metadata") or {}
            if not task_id:
                raise HTTPException(status_code=400, detail="task_id is required")

            approval = await hub.approvals.request(
                task_id=task_id,
                gate=gate,
                requested_by=requested_by,
                targets=targets,
                metadata=metadata,
            )
            return {"ok": True, "approval": approval.to_dict()}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to request approval: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/approvals/{approval_id}/approve")
    async def approve_request(approval_id: str, request: Request):
        """Approve a pending request."""
        try:
            body = await request.json()
            decided_by = body.get("decided_by", "web")
            note = body.get("note")
            approval = await hub.approvals.approve(approval_id, decided_by, note)
            if not approval:
                raise HTTPException(status_code=404, detail="Approval not found")
            return {"ok": True, "approval": approval.to_dict()}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to approve request: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/approvals/{approval_id}/reject")
    async def reject_request(approval_id: str, request: Request):
        """Reject a pending request."""
        try:
            body = await request.json()
            decided_by = body.get("decided_by", "web")
            note = body.get("note")
            approval = await hub.approvals.reject(approval_id, decided_by, note)
            if not approval:
                raise HTTPException(status_code=404, detail="Approval not found")
            return {"ok": True, "approval": approval.to_dict()}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to reject request: {e}")
            raise HTTPException(status_code=500, detail=str(e))
