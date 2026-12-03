def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_member_project(client, register_user, login):
    owner = register_user("Agile Owner", "agile-owner@example.com")
    outsider = register_user("Agile Outsider", "agile-outsider@example.com")
    owner_headers = auth_headers(login("agile-owner@example.com"))
    outsider_headers = auth_headers(login("agile-outsider@example.com"))
    project = client.post(
        "/api/projects",
        headers=owner_headers,
        json={"name": "Agile Workspace", "description": "Agile flow"},
    ).json()
    return owner, owner_headers, outsider_headers, project


def create_issue(client, headers, project_id, **overrides):
    payload = {
        "project_id": project_id,
        "title": "Plan a release",
        "description": "Coordinate the release work.",
        **overrides,
    }
    response = client.post("/api/tasks", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_issue_metadata_components_and_owner_policy(client, register_user, login):
    owner, owner_headers, outsider_headers, project = create_member_project(
        client, register_user, login
    )
    assert project["key"]
    assert project["board_mode"] == "kanban"

    assert client.post(
        f"/api/projects/{project['id']}/components",
        headers=outsider_headers,
        json={"name": "API"},
    ).status_code == 403
    component_response = client.post(
        f"/api/projects/{project['id']}/components",
        headers=owner_headers,
        json={"name": "API", "description": "Backend services"},
    )
    assert component_response.status_code == 201
    component = component_response.json()

    issue = create_issue(
        client,
        owner_headers,
        project["id"],
        issue_type="Story",
        story_points=5,
        component_id=component["id"],
        assignee_id=owner["id"],
    )
    assert issue["issue_key"] == f"{project['key']}-{issue['id']}"
    assert issue["issue_type"] == "Story"
    assert issue["reporter_id"] == owner["id"]
    assert issue["reporter"]["id"] == owner["id"]
    assert issue["component_name"] == "API"
    assert issue["story_points"] == 5


def test_sprint_planning_lifecycle_burndown_and_backlog(client, register_user, login):
    owner, owner_headers, outsider_headers, project = create_member_project(
        client, register_user, login
    )
    completed_issue = create_issue(
        client,
        owner_headers,
        project["id"],
        story_points=3,
        assignee_id=owner["id"],
    )
    rollover_issue = create_issue(
        client,
        owner_headers,
        project["id"],
        title="Follow-up work",
        story_points=2,
        assignee_id=owner["id"],
    )
    sprint_response = client.post(
        f"/api/projects/{project['id']}/sprints",
        headers=owner_headers,
        json={"name": "Sprint 1", "goal": "Ship release planning"},
    )
    assert sprint_response.status_code == 201
    sprint = sprint_response.json()
    assert client.get(
        f"/api/projects/{project['id']}/sprints", headers=outsider_headers
    ).status_code == 403
    assert client.post(
        f"/api/projects/{project['id']}/sprints",
        headers=outsider_headers,
        json={"name": "Unauthorized sprint"},
    ).status_code == 403

    assert client.patch(
        f"/api/tasks/{completed_issue['id']}",
        headers=owner_headers,
        json={"sprint_id": sprint["id"]},
    ).status_code == 200
    assert client.patch(
        f"/api/tasks/{rollover_issue['id']}",
        headers=owner_headers,
        json={"sprint_id": sprint["id"]},
    ).status_code == 200
    assert client.get(
        f"/api/projects/{project['id']}/backlog", headers=owner_headers
    ).json() == []

    assert client.post(
        f"/api/sprints/{sprint['id']}/start", headers=owner_headers
    ).status_code == 200
    burndown = client.get(
        f"/api/sprints/{sprint['id']}/burndown", headers=owner_headers
    ).json()
    assert burndown["initial_remaining_points"] == 5
    assert burndown["points"][-1]["actual_remaining_points"] == 5

    another_sprint = client.post(
        f"/api/projects/{project['id']}/sprints",
        headers=owner_headers,
        json={"name": "Sprint 2"},
    ).json()
    assert client.post(
        f"/api/sprints/{another_sprint['id']}/start", headers=owner_headers
    ).status_code == 409

    assert client.patch(
        f"/api/tasks/{completed_issue['id']}",
        headers=owner_headers,
        json={"status": "Completed"},
    ).status_code == 200
    burndown = client.get(
        f"/api/sprints/{sprint['id']}/burndown", headers=owner_headers
    ).json()
    assert burndown["points"][-1]["actual_remaining_points"] == 2

    completed = client.post(
        f"/api/sprints/{sprint['id']}/complete", headers=owner_headers
    )
    assert completed.status_code == 200
    backlog = client.get(
        f"/api/projects/{project['id']}/backlog", headers=owner_headers
    ).json()
    assert [issue["id"] for issue in backlog] == [rollover_issue["id"]]


def test_completed_unplanned_issues_are_not_in_backlog(client, register_user, login):
    owner, owner_headers, _, project = create_member_project(client, register_user, login)
    completed_issue = create_issue(
        client,
        owner_headers,
        project["id"],
        title="Already completed",
        description="Completed tasks are not planned backlog work.",
        assignee_id=owner["id"],
    )
    pending_issue = create_issue(
        client,
        owner_headers,
        project["id"],
        title="Still pending",
    )
    assert client.patch(
        f"/api/tasks/{completed_issue['id']}",
        headers=owner_headers,
        json={"status": "Completed"},
    ).status_code == 200

    backlog = client.get(
        f"/api/projects/{project['id']}/backlog", headers=owner_headers
    )
    assert backlog.status_code == 200
    assert [issue["id"] for issue in backlog.json()] == [pending_issue["id"]]


def test_issue_links_saved_search_and_project_workflow_pbacs(client, register_user, login):
    _, owner_headers, outsider_headers, project = create_member_project(
        client, register_user, login
    )
    first = create_issue(client, owner_headers, project["id"], labels=["release"])
    second = create_issue(
        client, owner_headers, project["id"], title="Review release notes"
    )
    link_response = client.post(
        f"/api/tasks/{first['id']}/links",
        headers=owner_headers,
        json={"target_issue_key": second["issue_key"], "link_type": "blocks"},
    )
    assert link_response.status_code == 201
    assert link_response.json()["target_issue_key"] == second["issue_key"]
    assert len(
        client.get(f"/api/tasks/{second['id']}/links", headers=owner_headers).json()
    ) == 1
    assert client.post(
        f"/api/tasks/{first['id']}/links",
        headers=owner_headers,
        json={"target_task_id": first["id"], "link_type": "relates to"},
    ).status_code == 400
    assert client.get(
        f"/api/tasks/{first['id']}/links", headers=outsider_headers
    ).status_code == 403

    query = f"project = {project['key']} AND status = 'Todo' AND labels = 'release' ORDER BY created DESC"
    results = client.get(
        "/api/issues/search", headers=owner_headers, params={"jql": query}
    )
    assert results.status_code == 200, results.text
    assert results.json()["total"] == 1
    saved = client.post(
        "/api/filters",
        headers=owner_headers,
        json={"name": "Open release work", "jql": query},
    )
    assert saved.status_code == 201
    assert len(client.get("/api/filters", headers=owner_headers).json()) == 1
    assert client.get("/api/filters", headers=outsider_headers).json() == []
    assert client.delete(
        f"/api/filters/{saved.json()['id']}", headers=outsider_headers
    ).status_code == 403
    assert client.post(
        "/api/filters",
        headers=owner_headers,
        json={"name": "Broken query", "jql": "random nonsense"},
    ).status_code == 422

    assert client.patch(
        f"/api/projects/{project['id']}",
        headers=owner_headers,
        json={"workflow_transitions": [["Todo", "In Progress"]]},
    ).status_code == 200
    assert client.patch(
        f"/api/tasks/{first['id']}",
        headers=owner_headers,
        json={"status": "Completed"},
    ).status_code == 400
    assert client.patch(
        f"/api/tasks/{first['id']}",
        headers=owner_headers,
        json={"status": "In Progress"},
    ).status_code == 200
