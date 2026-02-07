"""Tests for game automation action validation."""

from plugins.game_automation.control.validation import ActionSpec, ActionValidator


def test_basic_move_valid():
    validator = ActionValidator.with_basic_specs()
    result = validator.validate({"action": "move", "x": 1, "y": 2})
    assert result.is_valid


def test_missing_action_type():
    validator = ActionValidator.with_basic_specs()
    result = validator.validate({"x": 1})
    assert not result.is_valid


def test_unknown_action_disallowed():
    validator = ActionValidator()
    result = validator.validate({"action": "unknown"})
    assert not result.is_valid


def test_unknown_action_allowed():
    validator = ActionValidator(allow_unknown_actions=True)
    result = validator.validate({"action": "unknown"})
    assert result.is_valid
    assert len(result.warnings) == 1


def test_required_field_missing():
    validator = ActionValidator.with_basic_specs()
    result = validator.validate({"action": "move", "x": 1})
    assert not result.is_valid


def test_press_requires_non_empty_key():
    validator = ActionValidator.with_basic_specs()
    result = validator.validate({"action": "press", "key": ""})
    assert not result.is_valid


def test_extra_field_warning():
    spec = ActionSpec(
        name="ping",
        required_fields={"value": (int,)},
        allow_extra_fields=False,
    )
    validator = ActionValidator()
    validator.register_spec(spec)
    result = validator.validate({"action": "ping", "value": 1, "extra": "x"})
    assert result.is_valid
    assert len(result.warnings) == 1


def test_click_allows_element_selector():
    validator = ActionValidator.with_basic_specs()
    result = validator.validate({"action": "click", "element": "inventory_button"})
    assert result.is_valid


def test_click_requires_target_or_coords():
    validator = ActionValidator.with_basic_specs()
    result = validator.validate({"action": "click"})
    assert not result.is_valid


def test_follow_route_requires_name():
    validator = ActionValidator.with_basic_specs()
    result = validator.validate(
        {"action": "follow_route", "route_name": "commons_loop"}
    )
    assert result.is_valid
    missing = validator.validate({"action": "follow_route"})
    assert not missing.is_valid
