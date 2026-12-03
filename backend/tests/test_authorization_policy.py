from copy import deepcopy
import json
from pathlib import Path

import pytest

from app.core.config import settings
from app.core.policy import (
    PolicyConfigurationError,
    evaluate_policy,
    load_policy,
)


@pytest.fixture
def policy():
    return load_policy(settings.authorization_policy_file)


def context(*, member=True, actor_id=1, **resource):
    return {
        "subject": {
            "id": actor_id,
            "is_member": member,
            "is_project_owner": resource.get("project_owner_id") == actor_id,
        },
        "resource": resource,
        "proposed": {},
    }


@pytest.mark.parametrize(
    "action",
    [
        "view_project",
        "create_task",
        "view_activity",
        "manage_sprints",
    ],
)
def test_project_member_policies(policy, action):
    assert evaluate_policy(policy, "Project", action, context(member=True))
    assert not evaluate_policy(policy, "Project", action, context(member=False))


@pytest.mark.parametrize(
    "action",
    [
        "update_project",
        "delete_project",
        "manage_members",
        "manage_components",
        "manage_workflow",
    ],
)
def test_project_owner_policies(policy, action):
    assert evaluate_policy(policy, "Project", action, context(owner_id=1))
    assert not evaluate_policy(policy, "Project", action, context(owner_id=2))


@pytest.mark.parametrize(
    "action",
    [
        "view_task",
        "add_comment",
        "manage_checklist",
        "manage_attachments",
        "manage_task_links",
    ],
)
def test_task_collaboration_requires_membership(policy, action):
    assert evaluate_policy(policy, "Task", action, context(member=True))
    assert not evaluate_policy(policy, "Task", action, context(member=False))


@pytest.mark.parametrize("action", ["update_task", "complete_task"])
def test_task_editor_policy_allows_creator_or_assignee_only(policy, action):
    assert evaluate_policy(
        policy, "Task", action, context(member=True, creator_id=1, assignee_id=3)
    )
    assert evaluate_policy(
        policy, "Task", action, context(member=True, creator_id=3, assignee_id=1)
    )
    assert not evaluate_policy(
        policy, "Task", action, context(member=True, creator_id=2, assignee_id=3)
    )
    assert not evaluate_policy(
        policy, "Task", action, context(member=False, creator_id=1, assignee_id=1)
    )


def test_task_deletion_requires_project_owner_and_todo(policy):
    assert evaluate_policy(
        policy,
        "Task",
        "delete_task",
        context(member=True, project_owner_id=1, status="Todo"),
    )
    assert not evaluate_policy(
        policy,
        "Task",
        "delete_task",
        context(member=True, project_owner_id=1, status="Completed"),
    )
    assert not evaluate_policy(
        policy,
        "Task",
        "delete_task",
        context(member=True, project_owner_id=2, status="Todo"),
    )


def test_attachment_deletion_allows_uploader_or_project_owner(policy):
    uploader_context = context(member=True)
    uploader_context["proposed"]["uploader_id"] = 1
    assert evaluate_policy(policy, "Task", "delete_attachment", uploader_context)

    owner_context = context(member=True, project_owner_id=1)
    owner_context["proposed"]["uploader_id"] = 2
    assert evaluate_policy(policy, "Task", "delete_attachment", owner_context)

    other_member = context(member=True, project_owner_id=2)
    other_member["proposed"]["uploader_id"] = 3
    assert not evaluate_policy(policy, "Task", "delete_attachment", other_member)
    assert not evaluate_policy(
        policy, "Task", "delete_attachment", context(member=False, project_owner_id=1)
    )


@pytest.mark.parametrize("action", ["view_notification", "update_notification"])
def test_notification_policy_requires_recipient_and_membership(policy, action):
    assert evaluate_policy(
        policy, "Notification", action, context(member=True, user_id=1)
    )
    assert not evaluate_policy(
        policy, "Notification", action, context(member=True, user_id=2)
    )
    assert not evaluate_policy(
        policy, "Notification", action, context(member=False, user_id=1)
    )


@pytest.mark.parametrize(
    "action", ["view_saved_filter", "update_saved_filter", "delete_saved_filter"]
)
def test_saved_filter_policy_is_user_scoped(policy, action):
    assert evaluate_policy(policy, "SavedFilter", action, context(user_id=1))
    assert not evaluate_policy(policy, "SavedFilter", action, context(user_id=2))


def test_policy_denies_unknown_actions_and_deny_rules_override_allows(policy):
    assert not evaluate_policy(policy, "Project", "unknown_action", context(owner_id=1))
    policy_with_deny = deepcopy(policy)
    policy_with_deny["rules"].append(
        {
            "resource": "Project",
            "actions": ["view_project"],
            "effect": "deny",
            "when": {"truthy": {"field": "subject.is_member"}},
        }
    )
    assert not evaluate_policy(
        policy_with_deny, "Project", "view_project", context(member=True)
    )


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        ({"ne": [{"field": "subject.id"}, 2]}, True),
        ({"in": [{"field": "subject.id"}, [1, 2]]}, True),
        ({"in": [{"field": "subject.id"}, [2, 3]]}, False),
        ({"contains": [["Todo", "In Progress"], "Todo"]}, True),
        ({"not": {"truthy": {"field": "subject.is_member"}}}, False),
    ],
)
def test_policy_condition_operators(condition, expected):
    policy = {
        "version": 1,
        "default_effect": "deny",
        "rules": [
            {
                "resource": "Project",
                "actions": ["view_project"],
                "effect": "allow",
                "when": condition,
            }
        ],
    }
    from app.core.policy import _validate_policy

    assert evaluate_policy(
        _validate_policy(policy), "Project", "view_project", context(member=True)
    ) is expected


def test_yaml_policy_file_is_loaded_safely(tmp_path):
    policy_path = tmp_path / "policy.yaml"
    policy_path.write_text(
        "version: 1\n"
        "default_effect: deny\n"
        "rules:\n"
        "  - resource: Project\n"
        "    actions: [view_project]\n"
        "    effect: allow\n"
        "    when:\n"
        "      truthy:\n"
        "        field: subject.is_member\n",
        encoding="utf-8",
    )
    loaded = load_policy(policy_path)
    assert evaluate_policy(loaded, "Project", "view_project", context(member=True))
    assert not evaluate_policy(loaded, "Project", "view_project", context(member=False))


def test_yaml_self_referential_alias_is_rejected(tmp_path):
    policy_path = tmp_path / "recursive.yaml"
    policy_path.write_text(
        "version: 1\n"
        "default_effect: deny\n"
        "rules: &rules\n"
        "  - resource: Project\n"
        "    actions: [view_project]\n"
        "    effect: allow\n"
        "    when: &condition\n"
        "      not: *condition\n",
        encoding="utf-8",
    )
    with pytest.raises(PolicyConfigurationError):
        load_policy(policy_path)


def test_policy_configuration_tracks_default_file():
    assert Path(settings.authorization_policy_file).is_file()
    assert load_policy(settings.authorization_policy_file)["default_effect"] == "deny"


def test_api_authorization_uses_configured_policy_file(
    client, register_user, login, monkeypatch, tmp_path
):
    register_user("Policy Owner", "policy-owner@example.com")
    headers = {
        "Authorization": f"Bearer {login('policy-owner@example.com')}"
    }
    project_response = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "Policy test", "description": "Configurable PBAC"},
    )
    assert project_response.status_code == 201
    project_id = project_response.json()["id"]

    deny_path = tmp_path / "deny.yaml"
    deny_path.write_text(
        "version: 1\n"
        "default_effect: deny\n"
        "rules:\n"
        "  - resource: Project\n"
        "    actions: [update_project]\n"
        "    effect: allow\n"
        "    when: {eq: [{field: subject.id}, {field: resource.owner_id}]}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "authorization_policy_file", deny_path)
    assert client.get(f"/api/projects/{project_id}", headers=headers).status_code == 403

    allow_path = tmp_path / "allow.yaml"
    allow_path.write_text(
        "version: 1\n"
        "default_effect: deny\n"
        "rules:\n"
        "  - resource: Project\n"
        "    actions: [view_project]\n"
        "    effect: allow\n"
        "    when: {truthy: {field: subject.is_member}}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "authorization_policy_file", allow_path)
    assert client.get(f"/api/projects/{project_id}", headers=headers).status_code == 200


@pytest.mark.parametrize(
    "contents",
    [
        '{"version": 1, "default_effect": "allow", "rules": []}',
        json.dumps(
            {
                "version": 1,
                "default_effect": "deny",
                "rules": [
                    {
                        "resource": "Project",
                        "actions": ["view_project"],
                        "effect": "allow",
                        "when": {"eq": [{"field": "subject.password_hash"}, "x"]},
                    }
                ],
            }
        ),
        '{"version": 1, "default_effect": "deny", "rules": [{"resource": "Project"}]}',
    ],
)
def test_invalid_policy_fails_closed(tmp_path, contents):
    policy_path = tmp_path / "invalid.json"
    policy_path.write_text(contents, encoding="utf-8")
    with pytest.raises(PolicyConfigurationError):
        load_policy(policy_path)


def test_missing_policy_fails_closed(tmp_path):
    with pytest.raises(PolicyConfigurationError):
        load_policy(tmp_path / "missing.json")
