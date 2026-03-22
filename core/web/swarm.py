from typing import Dict, Any, List
from datetime import datetime
from pathlib import Path
import json
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_swarm_routes(app: FastAPI, hub: ManagerHub):
    swarm_proposals_path = Path("artifacts/swarm_proposals.json")
    swarm_seed = [
        {
            "id": "proposal_1",
            "title": "Enable distributed vector search",
            "description": "Increase capability for RAG by adding vector nodes.",
            "votes": {"yes": 5, "no": 1},
            "status": "voting",
        },
        {
            "id": "proposal_2",
            "title": "Upgrade IPC buffer size",
            "description": "Reduce latency for high-volume gRPC calls.",
            "votes": {"yes": 12, "no": 0},
            "status": "accepted",
        },
    ]

    def _normalize_swarm_proposal(raw: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": raw.get("id"),
            "title": raw.get("title"),
            "description": raw.get("description"),
            "votes": raw.get("votes") or {"yes": 0, "no": 0},
            "status": raw.get("status") or "voting",
            "decided_at": raw.get("decided_at"),
            "task_id": raw.get("task_id"),
        }

    def _load_swarm_proposals() -> List[Dict[str, Any]]:
        if not swarm_proposals_path.exists():
            return [_normalize_swarm_proposal(item) for item in swarm_seed]
        try:
            payload = json.loads(swarm_proposals_path.read_text(encoding="utf-8"))
            raw = payload.get("proposals") if isinstance(payload, dict) else payload
            if isinstance(raw, list):
                return [_normalize_swarm_proposal(item or {}) for item in raw]
        except Exception:
            pass
        return [_normalize_swarm_proposal(item) for item in swarm_seed]

    def _save_swarm_proposals(proposals: List[Dict[str, Any]]) -> None:
        try:
            swarm_proposals_path.parent.mkdir(parents=True, exist_ok=True)
            swarm_proposals_path.write_text(
                json.dumps({"proposals": proposals}, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.error(f"Failed to save swarm proposals: {exc}")

    @app.get("/swarm/nodes/list")
    async def swarm_nodes_list():
        try:
            nodes = hub.list_swarm_nodes()
            return {"nodes": nodes, "count": len(nodes)}
        except Exception as e:
            logger.error(f"Web: Failed to list swarm nodes: {e}")
            raise HTTPException(status_code=500, detail="Failed to list swarm nodes")

    @app.post("/swarm/nodes/register")
    async def swarm_nodes_register(request: Request):
        try:
            payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON payload")

        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="Invalid registration payload")

        node_id = payload.get("node_id") or payload.get("id")
        if not node_id:
            raise HTTPException(status_code=400, detail="node_id required")
        node_type = payload.get("node_type") or "external_system"
        capabilities = payload.get("capabilities") or []
        if not isinstance(capabilities, list):
            capabilities = []
        metadata = payload.get("metadata") or {}
        intelligence_level = payload.get("intelligence_level")

        try:
            node = hub.register_swarm_node(
                node_id=str(node_id),
                node_type=str(node_type),
                capabilities=[str(cap) for cap in capabilities],
                metadata=metadata if isinstance(metadata, dict) else {},
                intelligence_level=intelligence_level,
            )
            return {"ok": True, "node": node}
        except Exception as e:
            logger.error(f"Web: Failed to register swarm node {node_id}: {e}")
            raise HTTPException(status_code=500, detail="Failed to register swarm node")

    @app.post("/swarm/nodes/heartbeat")
    async def swarm_nodes_heartbeat(request: Request):
        try:
            payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON payload")

        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="Invalid heartbeat payload")

        node_id = payload.get("node_id") or payload.get("id")
        if not node_id:
            raise HTTPException(status_code=400, detail="node_id required")
        metadata = payload.get("metadata") or {}
        capabilities = payload.get("capabilities")
        node_type = payload.get("node_type")

        try:
            result = hub.heartbeat_swarm_node(
                node_id=str(node_id),
                metadata=metadata if isinstance(metadata, dict) else {},
                capabilities=capabilities if isinstance(capabilities, list) else None,
                node_type=str(node_type) if node_type else None,
            )
            return {"ok": True, "result": result}
        except Exception as e:
            logger.error(f"Web: Failed to heartbeat swarm node {node_id}: {e}")
            raise HTTPException(
                status_code=500, detail="Failed to heartbeat swarm node"
            )

    @app.get("/swarm/proposals")
    async def list_swarm_proposals():
        proposals = _load_swarm_proposals()
        return {"proposals": proposals}

    @app.post("/swarm/vote")
    async def swarm_vote(request: Request):
        body = await request.json()
        proposal_id = body.get("id")
        vote = body.get("vote")
        if not proposal_id or vote not in {"yes", "no"}:
            raise HTTPException(status_code=400, detail="Invalid proposal vote")
        proposals = _load_swarm_proposals()
        proposal = next((p for p in proposals if p.get("id") == proposal_id), None)
        if not proposal:
            raise HTTPException(status_code=404, detail="Proposal not found")
        votes = proposal.get("votes") or {}
        yes_votes = int(votes.get("yes") or 0)
        no_votes = int(votes.get("no") or 0)
        if vote == "yes":
            yes_votes += 1
        else:
            no_votes += 1
        proposal["votes"] = {"yes": yes_votes, "no": no_votes}
        status = (proposal.get("status") or "voting").lower()
        task_id = proposal.get("task_id")
        if status == "voting":
            if vote == "yes":
                proposal["status"] = "accepted"
                proposal["decided_at"] = datetime.utcnow().isoformat()
                if not task_id:
                    try:
                        task_id = hub.tasks.add_task(
                            priority="medium",
                            title=f"Swarm Proposal: {proposal.get('title', 'Untitled')}",
                            description=(
                                f"{proposal.get('description', '')}\n\n"
                                f"Source proposal: {proposal_id}"
                            ),
                        )
                        proposal["task_id"] = task_id
                    except Exception as exc:
                        logger.error(
                            f"Swarm: Failed to create task for {proposal_id}: {exc}"
                        )
                        proposal["task_error"] = str(exc)
            else:
                proposal["status"] = "rejected"
                proposal["decided_at"] = datetime.utcnow().isoformat()
        _save_swarm_proposals(proposals)
        logger.info(f"Swarm: Human operator voted {vote} on {proposal_id}")
        return {
            "ok": True,
            "message": "Vote recorded in swarm consensus",
            "proposal": proposal,
            "task_id": task_id,
        }
