def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def setup_users(client, register_user, login):
    owner = register_user("Owner", "owner@example.com")
    teammate = register_user("Teammate", "teammate@example.com")
    outsider = register_user("Outsider", "outsider@example.com")
    return {
        "owner": (owner, auth_headers(login("owner@example.com"))),
        "teammate": (teammate, auth_headers(login("teammate@example.com"))),
        "outsider": (outsider, auth_headers(login("outsider@example.com"))),
    }


def create_project(client, headers):
    response = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "Launch", "description": "First release"},
    )
    assert response.status_code == 201
    return response.json()


def test_project_crud_and_member_management(client, register_user, login):
    users = setup_users(client, register_user, login)
    owner_id, owner_headers = users["owner"]
    teammate_id, teammate_headers = users["teammate"]
    project = create_project(client, owner_headers)

    assert client.get(f"/api/projects/{project['id']}", headers=teammate_headers).status_code == 403
    assert client.get(f"/api/projects/{project['id']}", headers=owner_headers).status_code == 200
    assert client.patch(
        f"/api/projects/{project['id']}",
        headers=teammate_headers,
        json={"name": "Changed"},
    ).status_code == 403
    assert client.patch(
        f"/api/projects/{project['id']}",
        headers=owner_headers,
        json={"name": "Release"},
    ).json()["name"] == "Release"

    assert client.post(
        f"/api/projects/{project['id']}/members",
        headers=owner_headers,
        json={"email": "teammate@example.com"},
    ).status_code == 201
    assert len(client.get("/api/projects", headers=teammate_headers).json()) == 1
    member_task = client.post(
        "/api/tasks",
        headers=teammate_headers,
        json={
            "project_id": project["id"],
            "title": "Member-created task",
            "description": "Created before membership removal.",
            "assignee_id": owner_id["id"],
        },
    )
    assert member_task.status_code == 201
    assigned_task = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "project_id": project["id"],
            "title": "Clear removed member assignment",
            "assignee_id": teammate_id["id"],
        },
    )
    assert assigned_task.status_code == 201
    assert client.delete(
        f"/api/projects/{project['id']}/members/{teammate_id['id']}",
        headers=owner_headers,
    ).status_code == 204
    assert client.get("/api/projects", headers=teammate_headers).json() == []
    assert client.get(
        f"/api/tasks/{member_task.json()['id']}",
        headers=teammate_headers,
    ).status_code == 403
    assert client.patch(
        f"/api/tasks/{member_task.json()['id']}",
        headers=teammate_headers,
        json={"title": "Updated after removal"},
    ).status_code == 403
    assert client.patch(
        f"/api/tasks/{member_task.json()['id']}",
        headers=teammate_headers,
        json={"status": "Completed"},
    ).status_code == 403
    assert client.get(
        f"/api/tasks/{member_task.json()['id']}",
        headers=owner_headers,
    ).json()["title"] == "Member-created task"
    assert client.get(
        f"/api/tasks/{assigned_task.json()['id']}",
        headers=owner_headers,
    ).json()["assignee_id"] is None
    assert client.delete(
        f"/api/projects/{project['id']}",
        headers=teammate_headers,
    ).status_code == 403
    assert client.delete(
        f"/api/projects/{project['id']}",
        headers=owner_headers,
    ).status_code == 204


def test_task_policy_creation_update_deletion_and_completion(
    client, register_user, login
):
    users = setup_users(client, register_user, login)
    (owner, owner_headers), (teammate, teammate_headers), (_, outsider_headers) = (
        users["owner"],
        users["teammate"],
        users["outsider"],
    )
    project = create_project(client, owner_headers)

    assert client.post(
        "/api/tasks",
        headers=outsider_headers,
        json={"project_id": project["id"], "title": "Blocked"},
    ).status_code == 403
    assert client.post(
        f"/api/projects/{project['id']}/members",
        headers=owner_headers,
        json={"email": "teammate@example.com"},
    ).status_code == 201

    created = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "project_id": project["id"],
            "title": "Implement API",
            "description": "Finish the core endpoints.",
            "assignee_id": teammate["id"],
        },
    )
    assert created.status_code == 201
    task = created.json()

    assert client.patch(
        f"/api/tasks/{task['id']}",
        headers=owner_headers,
        json={"title": "Updated by creator"},
    ).status_code == 200
    assert client.get(f"/api/tasks/{task['id']}", headers=outsider_headers).status_code == 403
    assert client.patch(
        f"/api/tasks/{task['id']}",
        headers=outsider_headers,
        json={"title": "Unauthorized"},
    ).status_code == 403
    assert client.patch(
        f"/api/tasks/{task['id']}",
        headers=teammate_headers,
        json={"title": "Updated by assignee"},
    ).status_code == 200
    assert client.patch(
        f"/api/tasks/{task['id']}",
        headers=teammate_headers,
        json={"status": "Completed"},
    ).status_code == 200
    assert client.delete(f"/api/tasks/{task['id']}", headers=teammate_headers).status_code == 403

    todo = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={"project_id": project["id"], "title": "Delete me", "description": "Todo task"},
    ).json()
    assert client.delete(f"/api/tasks/{todo['id']}", headers=teammate_headers).status_code == 403
    assert client.delete(f"/api/tasks/{todo['id']}", headers=owner_headers).status_code == 204

    in_progress = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={"project_id": project["id"], "title": "Keep me"},
    ).json()
    client.patch(
        f"/api/tasks/{in_progress['id']}",
        headers=owner_headers,
        json={"status": "In Progress"},
    )
    assert client.delete(
        f"/api/tasks/{in_progress['id']}",
        headers=owner_headers,
    ).status_code == 403


def test_subtasks_require_a_valid_parent_in_the_same_project(client, register_user, login):
    register_user("Owner", "owner@example.com")
    owner_headers = auth_headers(login("owner@example.com"))
    project = create_project(client, owner_headers)
    other_project = client.post(
        "/api/projects",
        headers=owner_headers,
        json={"name": "Other project"},
    ).json()
    parent = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "project_id": project["id"],
            "title": "Launch website",
            "issue_type": "Epic",
        },
    ).json()

    missing_parent = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "project_id": project["id"],
            "title": "Prepare launch copy",
            "issue_type": "Sub-task",
        },
    )
    assert missing_parent.status_code == 422

    child = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "project_id": project["id"],
            "title": "Prepare launch copy",
            "issue_type": "Sub-task",
            "parent_task_id": parent["id"],
        },
    )
    assert child.status_code == 201
    assert child.json()["parent_task_id"] == parent["id"]
    assert child.json()["parent_issue_key"] == parent["issue_key"]
    search = client.get(
        "/api/issues/search",
        headers=owner_headers,
        params={"jql": f"project = {project['key']} AND type = 'Sub-task'"},
    )
    assert search.status_code == 200
    assert [issue["id"] for issue in search.json()["items"]] == [child.json()["id"]]
    assert client.delete(
        f"/api/tasks/{parent['id']}",
        headers=owner_headers,
    ).status_code == 409

    cross_project_parent = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "project_id": other_project["id"],
            "title": "Cross-project child",
            "issue_type": "Sub-task",
            "parent_task_id": parent["id"],
        },
    )
    assert cross_project_parent.status_code == 400

    nested_subtask = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "project_id": project["id"],
            "title": "Nested child",
            "issue_type": "Sub-task",
            "parent_task_id": child.json()["id"],
        },
    )
    assert nested_subtask.status_code == 400

    parent_becomes_child = client.patch(
        f"/api/tasks/{parent['id']}",
        headers=owner_headers,
        json={"issue_type": "Sub-task", "parent_task_id": child.json()["id"]},
    )
    assert parent_becomes_child.status_code == 400
    assert client.delete(
        f"/api/projects/{project['id']}",
        headers=owner_headers,
    ).status_code == 204


def test_completion_requires_assignee_and_description(client, register_user, login):
    register_user("Owner", "owner@example.com")
    owner_headers = auth_headers(login("owner@example.com"))
    project = create_project(client, owner_headers)

    task = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={"project_id": project["id"], "title": "Incomplete"},
    ).json()
    assert client.patch(
        f"/api/tasks/{task['id']}",
        headers=owner_headers,
        json={"status": "Completed"},
    ).status_code == 400

    member = register_user("Member", "member@example.com")
    client.post(
        f"/api/projects/{project['id']}/members",
        headers=owner_headers,
        json={"email": "member@example.com"},
    )
    incomplete = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={"project_id": project["id"], "title": "Missing details", "assignee_id": member["id"]},
    ).json()
    assert client.patch(
        f"/api/tasks/{incomplete['id']}",
        headers=owner_headers,
        json={"status": "Completed"},
    ).status_code == 400


def test_unchanged_status_update_does_not_record_false_transition(client, register_user, login):
    owner = register_user("Owner", "owner@example.com")
    owner_headers = auth_headers(login("owner@example.com"))
    project = create_project(client, owner_headers)
    task = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={"project_id": project["id"], "title": "Keep status stable"},
    ).json()

    updated = client.patch(
        f"/api/tasks/{task['id']}",
        headers=owner_headers,
        json={"status": "Todo", "assignee_id": owner["id"]},
    )
    assert updated.status_code == 200
    activity = client.get(
        f"/api/projects/{project['id']}/activity", headers=owner_headers
    ).json()
    assert not any(
        event["summary"] == "moved Keep status stable from Todo to Todo"
        for event in activity
    )
    assert any(event["action"] == "task_assigned" for event in activity)


def test_task_description_update_does_not_report_unchanged_assignee(client, register_user, login):
    owner = register_user("Owner", "owner@example.com")
    owner_headers = auth_headers(login("owner@example.com"))
    project = create_project(client, owner_headers)
    task = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "project_id": project["id"],
            "title": "Keep assignment stable",
            "assignee_id": owner["id"],
        },
    ).json()

    updated = client.patch(
        f"/api/tasks/{task['id']}",
        headers=owner_headers,
        json={
            "description": "Updated task context.",
            "assignee_id": owner["id"],
            "labels": [],
        },
    )
    assert updated.status_code == 200
    activity = client.get(
        f"/api/projects/{project['id']}/activity", headers=owner_headers
    ).json()
    assert any(
        event["summary"] == "updated Keep assignment stable" for event in activity
    )
    assert not any(
        event["summary"] == "updated the assignee on Keep assignment stable"
        for event in activity
    )


def test_search_filter_and_pagination_use_database_queries(client, register_user, login):
    register_user("Owner", "owner@example.com")
    owner_headers = auth_headers(login("owner@example.com"))
    project = create_project(client, owner_headers)
    for title, status_value, priority in [
        ("Alpha feature", "Todo", "High"),
        ("Beta cleanup", "In Progress", "Low"),
        ("Alpha docs", "Todo", "Medium"),
    ]:
        created = client.post(
            "/api/tasks",
            headers=owner_headers,
            json={
                "project_id": project["id"],
                "title": title,
            },
        )
        assert created.status_code == 201
        updated = client.patch(
            f"/api/tasks/{created.json()['id']}",
            headers=owner_headers,
            json={"status": status_value, "priority": priority},
        )
        assert updated.status_code == 200

    result = client.get(
        f"/api/tasks?project_id={project['id']}&search=Alpha&status=Todo&page=1&page_size=1",
        headers=owner_headers,
    )
    assert result.status_code == 200
    assert result.json()["total"] == 2
    assert result.json()["page_size"] == 1
    assert len(result.json()["items"]) == 1
    priority_result = client.get(
        f"/api/tasks?project_id={project['id']}&priority=High",
        headers=owner_headers,
    )
    assert priority_result.status_code == 200
    assert priority_result.json()["total"] == 1
    sorted_result = client.get(
        f"/api/tasks?project_id={project['id']}&sort_by=priority&sort_order=asc",
        headers=owner_headers,
    )
    assert sorted_result.status_code == 200
    assert sorted_result.json()["items"][0]["priority"] == "High"


def test_due_date_is_date_only_and_dashboard_uses_database_stats(client, register_user, login):
    owner = register_user("Owner", "owner@example.com")
    owner_headers = auth_headers(login("owner@example.com"))
    project = create_project(client, owner_headers)
    task = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "project_id": project["id"],
            "title": "Date and dashboard check",
            "description": "Completed task details.",
            "assignee_id": owner["id"],
            "due_date": "2027-01-15",
        },
    )
    assert task.status_code == 201
    assert task.json()["due_date"] == "2027-01-15"
    completed = client.patch(
        f"/api/tasks/{task.json()['id']}",
        headers=owner_headers,
        json={"status": "Completed"},
    )
    assert completed.status_code == 200

    dashboard = client.get("/api/dashboard", headers=owner_headers)
    assert dashboard.status_code == 200
    assert dashboard.json()["total_projects"] == 1
    assert dashboard.json()["active_projects"] == 1
    assert dashboard.json()["total_tasks"] == 1
    assert dashboard.json()["completed_tasks"] == 1
    assert dashboard.json()["pending_tasks"] == 0
    assert len(dashboard.json()["recent_projects"]) == 1
    assert dashboard.json()["recent_projects"][0]["task_count"] == 1
    assert dashboard.json()["recent_projects"][0]["completed_task_count"] == 1
    assert dashboard.json()["recent_projects"][0]["completion_percent"] == 100
    assert len(dashboard.json()["recent_tasks"]) == 1


def test_collaboration_workflows_and_activity_notifications_enforce_membership(
    client, register_user, login
):
    owner = register_user("Owner", "owner@example.com")
    member = register_user("Member", "member@example.com")
    register_user("Outsider", "outsider@example.com")
    owner_headers = auth_headers(login("owner@example.com"))
    member_headers = auth_headers(login("member@example.com"))
    outsider_headers = auth_headers(login("outsider@example.com"))
    project = create_project(client, owner_headers)

    assert client.post(
        f"/api/projects/{project['id']}/members",
        headers=owner_headers,
        json={"email": "member@example.com"},
    ).status_code == 201
    task_response = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "project_id": project["id"],
            "title": "Plan launch",
            "description": "Coordinate release checklist.",
            "assignee_id": member["id"],
            "labels": ["  launch ", "Launch", "planning"],
        },
    )
    assert task_response.status_code == 201
    task = task_response.json()
    assert task["labels"] == ["launch", "planning"]

    comment = client.post(
        f"/api/tasks/{task['id']}/comments",
        headers=member_headers,
        json={"body": "I will prepare the timeline."},
    )
    assert comment.status_code == 201
    assert comment.json()["author"]["id"] == member["id"]
    assert client.get(
        f"/api/tasks/{task['id']}/comments", headers=outsider_headers
    ).status_code == 403

    item = client.post(
        f"/api/tasks/{task['id']}/checklist",
        headers=member_headers,
        json={"text": "Draft the release notes"},
    )
    assert item.status_code == 201
    toggled = client.patch(
        f"/api/tasks/{task['id']}/checklist/{item.json()['id']}",
        headers=owner_headers,
        json={"is_completed": True},
    )
    assert toggled.status_code == 200
    assert toggled.json()["is_completed"] is True

    uploaded = client.post(
        f"/api/tasks/{task['id']}/attachments",
        headers=member_headers,
        files={"file": ("../release-notes.txt", b"release checklist", "text/plain")},
    )
    assert uploaded.status_code == 201
    attachment = uploaded.json()
    assert attachment["filename"] == "release-notes.txt"
    assert attachment["size"] == len(b"release checklist")
    downloaded = client.get(
        f"/api/tasks/{task['id']}/attachments/{attachment['id']}/download",
        headers=member_headers,
    )
    assert downloaded.status_code == 200
    assert downloaded.content == b"release checklist"
    assert client.get(
        f"/api/tasks/{task['id']}/attachments", headers=outsider_headers
    ).status_code == 403
    assert client.delete(
        f"/api/tasks/{task['id']}/attachments/{attachment['id']}",
        headers=outsider_headers,
    ).status_code == 403
    assert client.delete(
        f"/api/tasks/{task['id']}/attachments/{attachment['id']}",
        headers=owner_headers,
    ).status_code == 204

    activity = client.get(f"/api/projects/{project['id']}/activity", headers=member_headers)
    assert activity.status_code == 200
    assert {event["action"] for event in activity.json()} >= {
        "task_created",
        "commented",
        "checklist",
        "attachment",
    }
    assert client.get(
        f"/api/projects/{project['id']}/activity", headers=outsider_headers
    ).status_code == 403

    notifications = client.get("/api/notifications", headers=member_headers)
    assert notifications.status_code == 200
    assert notifications.json()["unread_count"] > 0
    member_notification_id = notifications.json()["items"][0]["id"]
    assert client.patch(
        f"/api/notifications/{member_notification_id}/read",
        headers=owner_headers,
    ).status_code == 403
    assert client.patch(
        "/api/notifications/read-all", headers=member_headers
    ).status_code == 204
    assert client.get("/api/notifications", headers=member_headers).json()["unread_count"] == 0
    assert client.get("/api/tasks/mine", headers=member_headers).json()["total"] == 1

    metrics = client.get(f"/api/projects/{project['id']}/metrics", headers=owner_headers)
    assert metrics.status_code == 200
    assert metrics.json() == {
        "total_tasks": 1,
        "todo_tasks": 1,
        "in_progress_tasks": 0,
        "completed_tasks": 0,
        "completion_percent": 0,
    }


def test_task_labels_are_bounded_and_project_cards_include_progress(client, register_user, login):
    owner = register_user("Owner", "owner@example.com")
    owner_headers = auth_headers(login("owner@example.com"))
    project = create_project(client, owner_headers)
    invalid = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={"project_id": project["id"], "title": "Bad labels", "labels": [""]},
    )
    assert invalid.status_code == 422

    task = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "project_id": project["id"],
            "title": "Progress task",
            "description": "Required for completion.",
            "assignee_id": owner["id"],
        },
    )
    assert task.status_code == 201
    assert client.patch(
        f"/api/tasks/{task.json()['id']}",
        headers=owner_headers,
        json={"status": "Completed"},
    ).status_code == 200
    listed_project = client.get("/api/projects", headers=owner_headers).json()[0]
    assert listed_project["task_count"] == 1
    assert listed_project["completed_task_count"] == 1
    assert listed_project["completion_percent"] == 100
