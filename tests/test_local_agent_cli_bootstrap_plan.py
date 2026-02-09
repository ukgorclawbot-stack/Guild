from plugins.local_agent_host.cli import _bootstrap_plan_from_recommendations


def test_bootstrap_plan_sets_dryrun_and_active_flags():
    recommend = {
        "recommendations": [
            {
                "purpose": "embeddings",
                "loadPayload": {
                    "backendType": "stub",
                    "backendId": "e",
                    "modelId": "e",
                    "modelPath": "C:/e.gguf",
                    "port": 8090,
                    "setActive": False,
                    "waitReadySec": 3,
                    "dryRun": True,
                },
            },
            {
                "purpose": "chat",
                "loadPayload": {
                    "backendType": "stub",
                    "backendId": "c",
                    "modelId": "c",
                    "modelPath": "C:/c.gguf",
                    "port": 8089,
                    "setActive": True,
                    "waitReadySec": 3,
                    "dryRun": True,
                },
            },
        ]
    }

    plan = _bootstrap_plan_from_recommendations(
        recommend,
        apply=False,
        purpose="both",
        wait_ready_sec=5,
        set_active_chat=True,
        set_active_embeddings=False,
        auto_port=True,
        chat_port=None,
        embeddings_port=None,
        backend_type_override=None,
    )
    assert len(plan) == 2
    assert plan[0]["dryRun"] is True
    assert plan[1]["dryRun"] is True
    assert plan[0]["waitReadySec"] == 5
    assert plan[1]["waitReadySec"] == 5
    assert plan[0]["setActive"] is False
    assert plan[1]["setActive"] is True
    # auto_port=True should remove fixed ports
    assert "port" not in plan[0]
    assert "port" not in plan[1]
