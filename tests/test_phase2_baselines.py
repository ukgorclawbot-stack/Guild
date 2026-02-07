from core.phase2 import (
    ActionSpace,
    AnnotationStore,
    BCImprovementTracker,
    CalibrationService,
    ConstraintEngine,
    CoordinationBus,
    CurriculumPlanner,
    DatasetRegistry,
    DemoRecorder,
    DeploymentManager,
    FailureMiningService,
    FeatureStore,
    ImitationModelRegistry,
    InputReplayService,
    MemoryStore,
    OfflineEvaluator,
    PlannerService,
    RewardModelBaseline,
    ReviewQueue,
    SandboxManager,
    SequenceModelingService,
    SkillLibrary,
    TrainingPipeline,
    WindowCaptureService,
)


def _exercise(service, method_name):
    method = getattr(service, method_name)
    result = method({"sample": True})
    assert result["success"] is True
    assert "record" in result


def test_phase2_baseline_services():
    services = [
        (WindowCaptureService(), "capture_frame"),
        (InputReplayService(), "record_event"),
        (FeatureStore(), "write_features"),
        (DemoRecorder(), "record_event"),
        (AnnotationStore(), "record_annotation"),
        (DatasetRegistry(), "register_dataset"),
        (ImitationModelRegistry(), "register_model"),
        (TrainingPipeline(), "run_stage"),
        (SequenceModelingService(), "add_sample"),
        (ActionSpace(), "register_action"),
        (RewardModelBaseline(), "record_preference"),
        (OfflineEvaluator(), "record_report"),
        (ConstraintEngine(), "register_rule"),
        (CalibrationService(), "record_run"),
        (FailureMiningService(), "record_failure"),
        (SandboxManager(), "record_snapshot"),
        (ReviewQueue(), "record_item"),
        (BCImprovementTracker(), "record_variant"),
        (SkillLibrary(), "register_skill"),
        (CurriculumPlanner(), "add_stage"),
        (CoordinationBus(), "record_message"),
        (PlannerService(), "record_plan"),
        (MemoryStore(), "record_memory"),
        (DeploymentManager(), "record_deployment"),
    ]

    for service, method_name in services:
        _exercise(service, method_name)
        assert service.telemetry.events_total == 1
