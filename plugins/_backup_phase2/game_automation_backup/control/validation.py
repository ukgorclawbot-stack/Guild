"""Action validation utilities for game automation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

ActionDict = Dict[str, Any]
FieldValidator = Callable[[Any], Optional[str]]
ActionValidatorFn = Callable[[ActionDict], Optional[str]]


@dataclass
class ActionValidationIssue:
    message: str
    field: Optional[str] = None
    severity: str = "error"

    def as_dict(self) -> Dict[str, Any]:
        return {"message": self.message, "field": self.field, "severity": self.severity}


@dataclass
class ActionValidationResult:
    errors: List[ActionValidationIssue] = field(default_factory=list)
    warnings: List[ActionValidationIssue] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0

    def as_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "errors": [issue.as_dict() for issue in self.errors],
            "warnings": [issue.as_dict() for issue in self.warnings],
        }


@dataclass
class ActionSpec:
    name: str
    required_fields: Dict[str, Tuple[type, ...]] = field(default_factory=dict)
    optional_fields: Dict[str, Tuple[type, ...]] = field(default_factory=dict)
    allow_extra_fields: bool = True
    field_validators: Dict[str, Sequence[FieldValidator]] = field(default_factory=dict)
    action_validators: Sequence[ActionValidatorFn] = field(default_factory=tuple)

    def validate(
        self, action: ActionDict, ignore_fields: Sequence[str] = ()
    ) -> ActionValidationResult:
        result = ActionValidationResult()
        expected_fields = set(self.required_fields) | set(self.optional_fields)
        ignore = set(ignore_fields)

        for field_name, expected_types in self.required_fields.items():
            if field_name not in action:
                result.errors.append(
                    ActionValidationIssue(
                        message=f"Missing required field '{field_name}'",
                        field=field_name,
                    )
                )
                continue
            self._validate_field_type(
                result, field_name, action[field_name], expected_types
            )

        for field_name, expected_types in self.optional_fields.items():
            if field_name in action:
                self._validate_field_type(
                    result, field_name, action[field_name], expected_types
                )

        if not self.allow_extra_fields:
            for field_name in action.keys():
                if field_name in expected_fields or field_name in ignore:
                    continue
                result.warnings.append(
                    ActionValidationIssue(
                        message=f"Unexpected field '{field_name}'",
                        field=field_name,
                        severity="warning",
                    )
                )

        for field_name, validators in self.field_validators.items():
            if field_name not in action:
                continue
            for validator in validators:
                message = validator(action[field_name])
                if message:
                    result.errors.append(
                        ActionValidationIssue(
                            message=message,
                            field=field_name,
                        )
                    )

        for validator in self.action_validators:
            message = validator(action)
            if message:
                result.errors.append(ActionValidationIssue(message=message))

        return result

    @staticmethod
    def _validate_field_type(
        result: ActionValidationResult,
        field_name: str,
        value: Any,
        expected_types: Tuple[type, ...],
    ) -> None:
        if expected_types and not isinstance(value, expected_types):
            expected = ", ".join(t.__name__ for t in expected_types)
            result.errors.append(
                ActionValidationIssue(
                    message=f"Field '{field_name}' must be of type {expected}",
                    field=field_name,
                )
            )


class ActionValidator:
    """Registry-driven validator for action payloads."""

    def __init__(
        self,
        allow_unknown_actions: bool = False,
        action_type_fields: Sequence[str] = ("action", "action_type", "type", "name"),
    ):
        self.allow_unknown_actions = allow_unknown_actions
        self.action_type_fields = tuple(action_type_fields)
        self._specs: Dict[str, ActionSpec] = {}

    def register_spec(self, spec: ActionSpec) -> None:
        self._specs[spec.name] = spec

    def register_specs(self, specs: Iterable[ActionSpec]) -> None:
        for spec in specs:
            self.register_spec(spec)

    def resolve_action_name(self, action: ActionDict) -> Optional[str]:
        for field_name in self.action_type_fields:
            value = action.get(field_name)
            if isinstance(value, str) and value.strip():
                return value
        return None

    def validate(self, action: ActionDict) -> ActionValidationResult:
        if not isinstance(action, dict):
            result = ActionValidationResult()
            result.errors.append(
                ActionValidationIssue(message="Action payload must be a dict")
            )
            return result

        action_name = self.resolve_action_name(action)
        if not action_name:
            result = ActionValidationResult()
            result.errors.append(
                ActionValidationIssue(
                    message="Action payload missing action type",
                    field="action",
                )
            )
            return result

        spec = self._specs.get(action_name)
        if spec is None:
            result = ActionValidationResult()
            if self.allow_unknown_actions:
                result.warnings.append(
                    ActionValidationIssue(
                        message=f"Unknown action type '{action_name}'",
                        field="action",
                        severity="warning",
                    )
                )
            else:
                result.errors.append(
                    ActionValidationIssue(
                        message=f"Unknown action type '{action_name}'",
                        field="action",
                    )
                )
            return result

        return spec.validate(action, ignore_fields=self.action_type_fields)

    @classmethod
    def with_basic_specs(cls) -> "ActionValidator":
        validator = cls()
        validator.register_specs(build_basic_action_specs())
        return validator


def range_validator(
    min_value: Optional[float] = None, max_value: Optional[float] = None
) -> FieldValidator:
    def _validate(value: Any) -> Optional[str]:
        try:
            numeric_value = float(value)
        except (TypeError, ValueError):
            return "Value must be numeric"
        if min_value is not None and numeric_value < min_value:
            return f"Value must be >= {min_value}"
        if max_value is not None and numeric_value > max_value:
            return f"Value must be <= {max_value}"
        return None

    return _validate


def non_empty_string() -> FieldValidator:
    def _validate(value: Any) -> Optional[str]:
        if not isinstance(value, str) or not value.strip():
            return "Value must be a non-empty string"
        return None

    return _validate


def choices_validator(choices: Sequence[Any]) -> FieldValidator:
    def _validate(value: Any) -> Optional[str]:
        if value not in choices:
            return f"Value must be one of {list(choices)}"
        return None

    return _validate


def require_any_fields(fields: Sequence[str]) -> ActionValidatorFn:
    def _validate(action: ActionDict) -> Optional[str]:
        for field_name in fields:
            value = action.get(field_name)
            if value is None:
                continue
            if isinstance(value, str):
                if value.strip():
                    return None
            else:
                return None
        field_list = ", ".join(fields)
        return f"Action must include at least one of: {field_list}"

    return _validate


def require_coordinates_or_target(
    coord_fields: Sequence[str] = ("x", "y"),
    target_fields: Sequence[str] = ("element", "selector", "target", "element_id"),
) -> ActionValidatorFn:
    def _validate(action: ActionDict) -> Optional[str]:
        has_coords = all(field in action for field in coord_fields)
        has_target = any(
            field in action and action.get(field) not in (None, "")
            for field in target_fields
        )
        if not has_coords and not has_target:
            coord_list = ", ".join(coord_fields)
            target_list = ", ".join(target_fields)
            return f"Action must include {coord_list} or one of: {target_list}"
        return None

    return _validate


def require_index_or_coordinates_or_target(
    index_field: str = "index",
    coord_fields: Sequence[str] = ("x", "y"),
    target_fields: Sequence[str] = ("element", "selector", "target", "element_id"),
) -> ActionValidatorFn:
    def _validate(action: ActionDict) -> Optional[str]:
        if action.get(index_field) is not None:
            return None
        has_coords = all(field in action for field in coord_fields)
        has_target = any(
            field in action and action.get(field) not in (None, "")
            for field in target_fields
        )
        if not has_coords and not has_target:
            coord_list = ", ".join(coord_fields)
            target_list = ", ".join(target_fields)
            return (
                f"Action must include {index_field} or "
                f"{coord_list} or one of: {target_list}"
            )
        return None

    return _validate


def build_basic_action_specs() -> List[ActionSpec]:
    return [
        ActionSpec(
            name="move",
            required_fields={"x": (int, float), "y": (int, float)},
            optional_fields={"z": (int, float), "speed": (int, float)},
        ),
        ActionSpec(
            name="click",
            optional_fields={
                "x": (int, float),
                "y": (int, float),
                "button": (str,),
                "duration": (int, float),
                "element": (str,),
                "selector": (str,),
                "target": (str, int),
                "element_id": (str,),
            },
            action_validators=(require_coordinates_or_target(),),
        ),
        ActionSpec(
            name="press",
            optional_fields={
                "key": (str,),
                "direction": (str,),
                "duration": (int, float),
            },
            field_validators={
                "key": (non_empty_string(),),
                "direction": (non_empty_string(),),
            },
            action_validators=(require_any_fields(["key", "direction"]),),
        ),
        ActionSpec(
            name="wait",
            optional_fields={"duration": (int, float)},
        ),
        ActionSpec(
            name="attack",
            required_fields={"target": (str, int)},
            optional_fields={"damage": (int, float)},
        ),
        ActionSpec(
            name="cast_spell",
            required_fields={"spell": (str,)},
            optional_fields={"mana_cost": (int, float)},
            field_validators={"spell": (non_empty_string(),)},
        ),
        ActionSpec(
            name="follow_route",
            optional_fields={
                "route_name": (str,),
                "route": (str,),
                "name": (str,),
                "forward": (bool,),
            },
            action_validators=(require_any_fields(["route_name", "route", "name"]),),
        ),
        ActionSpec(
            name="open_menu",
            optional_fields={"menu": (str,), "name": (str,)},
            action_validators=(require_any_fields(["menu", "name"]),),
        ),
        ActionSpec(
            name="close_menu",
            optional_fields={"menu": (str,), "name": (str,)},
        ),
        ActionSpec(
            name="toggle_menu",
            optional_fields={"menu": (str,), "name": (str,), "key": (str,)},
        ),
        ActionSpec(
            name="navigate_menu",
            optional_fields={
                "direction": (str,),
                "key": (str,),
                "count": (int, float),
                "duration": (int, float),
            },
            action_validators=(require_any_fields(["direction", "key"]),),
        ),
        ActionSpec(
            name="scroll",
            optional_fields={
                "direction": (str,),
                "amount": (int, float),
                "duration": (int, float),
            },
        ),
        ActionSpec(
            name="select_menu",
            optional_fields={
                "index": (int, float),
                "element": (str,),
                "selector": (str,),
                "element_id": (str,),
                "x": (int, float),
                "y": (int, float),
            },
            action_validators=(require_index_or_coordinates_or_target(),),
        ),
        ActionSpec(
            name="confirm",
            optional_fields={"key": (str,)},
        ),
        ActionSpec(
            name="cancel",
            optional_fields={"key": (str,)},
        ),
        ActionSpec(
            name="open_settings",
            optional_fields={"menu": (str,), "name": (str,)},
        ),
        ActionSpec(
            name="close_settings",
            optional_fields={"menu": (str,), "name": (str,)},
        ),
        ActionSpec(
            name="interact",
            optional_fields={"target": (str, int)},
        ),
    ]
