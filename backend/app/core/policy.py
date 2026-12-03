import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml


class PolicyConfigurationError(ValueError):
    """Raised when the authorization policy is invalid or unavailable."""


_RESOURCE_TYPES = {"Project", "Task", "Notification", "SavedFilter"}
_ALLOWED_FIELDS = {
    "subject.id",
    "subject.is_member",
    "subject.is_project_owner",
    "resource.id",
    "resource.owner_id",
    "resource.project_owner_id",
    "resource.creator_id",
    "resource.assignee_id",
    "resource.status",
    "resource.user_id",
    "proposed.assignee_id",
    "proposed.title",
    "proposed.description",
    "proposed.uploader_id",
}
_OPERATORS = {"eq", "ne", "in", "contains", "truthy"}
_MAX_POLICY_BYTES = 256 * 1024


def _validate_expression(
    expression: Any, *, depth: int = 0, ancestors: frozenset[int] = frozenset()
) -> None:
    if depth > 32:
        raise PolicyConfigurationError("Policy conditions may not exceed 32 levels.")
    if not isinstance(expression, dict) or len(expression) != 1:
        raise PolicyConfigurationError("Each policy condition must have one operator.")
    if id(expression) in ancestors:
        raise PolicyConfigurationError("Policy conditions may not contain YAML aliases to themselves.")
    ancestors = ancestors | {id(expression)}

    operator, operand = next(iter(expression.items()))
    if operator in {"all", "any"}:
        if not isinstance(operand, list) or not operand or len(operand) > 512:
            raise PolicyConfigurationError(f"'{operator}' conditions must be non-empty lists.")
        for child in operand:
            _validate_expression(child, depth=depth + 1, ancestors=ancestors)
        return
    if operator == "not":
        _validate_expression(operand, depth=depth + 1, ancestors=ancestors)
        return
    if operator not in _OPERATORS:
        raise PolicyConfigurationError(f"Unsupported policy operator: {operator}")

    if operator == "truthy":
        operands = [operand]
    else:
        if not isinstance(operand, list) or len(operand) != 2:
            raise PolicyConfigurationError(f"'{operator}' requires exactly two operands.")
        operands = operand

    for value in operands:
        if isinstance(value, dict):
            if (
                set(value) != {"field"}
                or not isinstance(value["field"], str)
                or value["field"] not in _ALLOWED_FIELDS
            ):
                raise PolicyConfigurationError("Policy references an unsupported context field.")
        elif isinstance(value, (dict, list)):
            if not isinstance(value, list) or any(
                isinstance(item, (dict, list))
                or not isinstance(item, (str, int, float, bool, type(None)))
                for item in value
            ):
                raise PolicyConfigurationError(
                    "Policy values must be scalar, scalar lists, or field references."
                )
        elif not isinstance(value, (str, int, float, bool, type(None))):
            raise PolicyConfigurationError("Policy values must be scalar.")


def _validate_policy(policy: Any) -> dict[str, Any]:
    if not isinstance(policy, dict) or set(policy) != {"version", "default_effect", "rules"}:
        raise PolicyConfigurationError("Policy must contain version, default_effect, and rules.")
    if (
        isinstance(policy["version"], bool)
        or policy["version"] != 1
        or policy["default_effect"] != "deny"
    ):
        raise PolicyConfigurationError("Only version 1 with default deny is supported.")
    if (
        not isinstance(policy["rules"], list)
        or not policy["rules"]
        or len(policy["rules"]) > 512
    ):
        raise PolicyConfigurationError("Policy must define at least one rule.")

    for rule in policy["rules"]:
        if not isinstance(rule, dict) or set(rule) != {
            "resource",
            "actions",
            "effect",
            "when",
        }:
            raise PolicyConfigurationError(
                "Each rule must contain resource, actions, effect, and when."
            )
        if not isinstance(rule["resource"], str) or rule["resource"] not in _RESOURCE_TYPES:
            raise PolicyConfigurationError("Policy rule uses an unsupported resource type.")
        if (
            not isinstance(rule["actions"], list)
            or not rule["actions"]
            or any(not isinstance(action, str) or not action for action in rule["actions"])
        ):
            raise PolicyConfigurationError("Policy rule actions must be non-empty strings.")
        if not isinstance(rule["effect"], str) or rule["effect"] not in {"allow", "deny"}:
            raise PolicyConfigurationError("Policy effects must be allow or deny.")
        _validate_expression(rule["when"])
    return policy


@lru_cache(maxsize=8)
def _load_policy_cached(path: str, modified_ns: int, file_size: int) -> dict[str, Any]:
    del modified_ns
    policy_path = Path(path)
    if file_size > _MAX_POLICY_BYTES:
        raise PolicyConfigurationError("Authorization policy exceeds the 256 KiB limit.")
    try:
        content = policy_path.read_text(encoding="utf-8")
        if policy_path.suffix.lower() == ".json":
            raw_policy = json.loads(content)
        elif policy_path.suffix.lower() in {".yaml", ".yml"}:
            raw_policy = yaml.safe_load(content)
        else:
            raise PolicyConfigurationError("Policy files must use .json, .yaml, or .yml.")
    except (OSError, UnicodeError, json.JSONDecodeError, yaml.YAMLError) as exc:
        raise PolicyConfigurationError(
            f"Unable to load authorization policy from {policy_path}."
        ) from exc
    return _validate_policy(raw_policy)


def load_policy(path: str | Path) -> dict[str, Any]:
    policy_path = Path(path).expanduser().resolve()
    try:
        stat = policy_path.stat()
    except OSError as exc:
        raise PolicyConfigurationError(
            f"Unable to access authorization policy at {policy_path}."
        ) from exc
    return _load_policy_cached(str(policy_path), stat.st_mtime_ns, stat.st_size)


def _resolve_operand(operand: Any, context: dict[str, Any]) -> Any:
    if not isinstance(operand, dict):
        return operand
    value: Any = context
    for part in operand["field"].split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def _matches(expression: dict[str, Any], context: dict[str, Any]) -> bool:
    operator, operand = next(iter(expression.items()))
    if operator == "all":
        return all(_matches(child, context) for child in operand)
    if operator == "any":
        return any(_matches(child, context) for child in operand)
    if operator == "not":
        return not _matches(operand, context)
    if operator == "truthy":
        return bool(_resolve_operand(operand, context))

    left = _resolve_operand(operand[0], context)
    right = _resolve_operand(operand[1], context)
    if operator == "eq":
        return left == right
    if operator == "ne":
        return left != right
    if operator == "in":
        try:
            return left in right if isinstance(right, (list, tuple, set, str)) else False
        except TypeError:
            return False
    if operator == "contains":
        try:
            return right in left if isinstance(left, (list, tuple, set, str)) else False
        except TypeError:
            return False
    return False


def evaluate_policy(
    policy: dict[str, Any], resource_type: str, action: str, context: dict[str, Any]
) -> bool:
    effects = [
        rule["effect"]
        for rule in policy["rules"]
        if rule["resource"] == resource_type
        and action in rule["actions"]
        and _matches(rule["when"], context)
    ]
    return "deny" not in effects and "allow" in effects
