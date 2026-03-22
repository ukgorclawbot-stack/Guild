from typing import Dict, Any
from fastapi import FastAPI, HTTPException
from core.phase2 import get_phase2_registry

def register_phase2_routes(app: FastAPI):
    phase2_registry = get_phase2_registry()
    phase2_component_map = {
        "window_capture": (phase2_registry.window_capture, "capture_frame"),
        "input_replay": (phase2_registry.input_replay, "record_event"),
        "feature_store": (phase2_registry.feature_store, "write_features"),
        "demo_capture": (phase2_registry.demo_capture, "record_event"),
        "annotation": (phase2_registry.annotation, "record_annotation"),
        "dataset_registry": (phase2_registry.dataset_registry, "register_dataset"),
        "imitation_models": (phase2_registry.imitation_models, "register_model"),
        "training_pipeline": (phase2_registry.training_pipeline, "run_stage"),
        "sequence_modeling": (phase2_registry.sequence_modeling, "add_sample"),
        "action_space": (phase2_registry.action_space, "register_action"),
        "reward_model": (phase2_registry.reward_model, "record_preference"),
        "policy_evaluator": (phase2_registry.policy_evaluator, "record_report"),
        "safety_constraints": (phase2_registry.safety_constraints, "register_rule"),
        "sim2real": (phase2_registry.sim2real, "record_run"),
        "active_learning": (phase2_registry.active_learning, "record_failure"),
        "sandbox": (phase2_registry.sandbox, "record_snapshot"),
        "human_review": (phase2_registry.human_review, "record_item"),
        "bc_improvement": (phase2_registry.bc_improvement, "record_variant"),
        "skills": (phase2_registry.skills, "register_skill"),
        "curriculum": (phase2_registry.curriculum, "add_stage"),
        "multi_agent": (phase2_registry.multi_agent, "record_message"),
        "task_planning": (phase2_registry.task_planning, "record_plan"),
        "memory": (phase2_registry.memory, "record_memory"),
        "deployment": (phase2_registry.deployment, "record_deployment"),
    }

    @app.get("/phase2/components")
    async def phase2_components():
        return {"components": sorted(phase2_component_map.keys())}

    @app.get("/phase2/telemetry")
    async def phase2_telemetry():
        return {"telemetry": phase2_registry.snapshot()}

    @app.get("/phase2/{component}/records")
    async def phase2_component_records(component: str):
        entry = phase2_component_map.get(component)
        if not entry:
            raise HTTPException(status_code=404, detail="Unknown Phase 2 component")
        service = entry[0]
        if not hasattr(service, "list_records"):
            raise HTTPException(
                status_code=400, detail="Component does not expose records"
            )
        return {"records": service.list_records()}

    @app.get("/phase2/{component}/latest")
    async def phase2_component_latest(component: str):
        entry = phase2_component_map.get(component)
        if not entry:
            raise HTTPException(status_code=404, detail="Unknown Phase 2 component")
        service = entry[0]
        if not hasattr(service, "latest"):
            raise HTTPException(
                status_code=400, detail="Component does not expose latest"
            )
        return {"record": service.latest()}

    @app.post("/phase2/{component}/record")
    async def phase2_component_record(component: str, payload: Dict[str, Any]):
        entry = phase2_component_map.get(component)
        if not entry:
            raise HTTPException(status_code=404, detail="Unknown Phase 2 component")
        service, method_name = entry
        method = getattr(service, method_name, None)
        if method is None:
            raise HTTPException(status_code=400, detail="Component method unavailable")
        result = method(payload)
        return {"result": result}
