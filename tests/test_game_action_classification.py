"""Tests for game automation action classification."""

from plugins.game_automation.actions import (
    ActionClassifier,
    ActionLogger,
    build_default_action_catalog,
)


def test_catalog_alias_resolution():
    catalog = build_default_action_catalog()
    definition = catalog.resolve("move_to")
    assert definition is not None
    assert definition.name == "move"
    assert definition.category == "movement"


def test_classify_move_alias():
    classifier = ActionClassifier(build_default_action_catalog())
    result = classifier.classify({"action": "move_to", "x": 1, "y": 2})
    assert result.action == "move"
    assert result.category == "movement"
    assert result.confidence >= 0.6


def test_classify_infer_press():
    classifier = ActionClassifier(build_default_action_catalog())
    result = classifier.classify({"key": "W"})
    assert result.action == "press"
    assert result.category == "input"


def test_classify_click_element():
    classifier = ActionClassifier(build_default_action_catalog())
    result = classifier.classify({"element": "inventory_button"})
    assert result.action == "click"
    assert result.category == "ui"


def test_classify_unknown():
    classifier = ActionClassifier(build_default_action_catalog())
    result = classifier.classify({"action": "totally_unknown"})
    assert result.category == "unknown"
    assert result.confidence <= 0.2


def test_classify_follow_route():
    classifier = ActionClassifier(build_default_action_catalog())
    result = classifier.classify({"route_name": "commons_loop"})
    assert result.action == "follow_route"
    assert result.category == "movement"


def test_action_logger_writes(tmp_path):
    log_path = tmp_path / "actions.jsonl"
    action_logger = ActionLogger(log_path)
    entry = action_logger.build_entry(
        action="move",
        category="movement",
        payload={"x": 1, "y": 2},
        result={"success": True},
        context={"position": {"x": 1, "y": 2}},
    )
    action_logger.log(entry)
    content = log_path.read_text(encoding="utf-8")
    assert "move" in content
