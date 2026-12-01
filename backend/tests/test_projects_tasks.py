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
        json={"project_id": project["id"], "title": "Member-created task"},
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
    assert len(dashboard.json()["recent_tasks"]) == 1
