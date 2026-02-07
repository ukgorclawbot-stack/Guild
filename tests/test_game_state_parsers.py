from plugins.game_automation.state.parsers import parse_dueling_diego_state


def test_parse_dueling_diego_prompts_from_strings():
    raw_state = {
        "dueling_diego": {
            "prompts": ["Left", "Slash", "Thrust"],
            "score": "12",
            "game_over": "false",
        }
    }
    state = parse_dueling_diego_state(raw_state)
    actions = [prompt["action"] for prompt in state["prompts"]]
    assert actions == ["left", "slash", "thrust"]
    assert state["score"] == 12
    assert state["game_over"] is False


def test_parse_dueling_diego_prompt_dict():
    raw_state = {
        "minigames": {
            "dueling": {
                "prompt": {"action": "Block", "ready": True, "id": "p1"},
                "score": 5,
                "complete": True,
            }
        }
    }
    state = parse_dueling_diego_state(raw_state)
    assert state["game_over"] is True
    assert state["score"] == 5
    assert state["prompts"][0]["action"] == "block"
    assert state["prompts"][0]["id"] == "p1"


def test_parse_dueling_diego_from_tokens():
    raw_state = {
        "detected_elements": ["Diego Prompt: Block", "Arrow Right"],
        "score": 0,
    }
    state = parse_dueling_diego_state(raw_state)
    actions = {prompt["action"] for prompt in state["prompts"]}
    assert "block" in actions
    assert "right" in actions


def test_parse_dueling_diego_events_with_metrics():
    raw_state = {
        "dueling_diego": {
            "events": [
                {
                    "type": "barrel_hop",
                    "eta_ms": 320,
                    "barrel_width_px": 64,
                    "swing_delay_ms": 40,
                }
            ],
            "now_ms": 1500,
        }
    }
    state = parse_dueling_diego_state(raw_state)
    assert state["events"][0]["type"] == "barrel_hop"
    assert state["events"][0]["eta_ms"] == 320
    assert state["events"][0]["barrel_width_px"] == 64
