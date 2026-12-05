import pytest

from tests.conftest import IS_POSTGRES


def test_new_task_gets_defaults(api):
    task = api.make("tasks")
    assert task["status"] == "open"
    assert task["priority"] == "medium"
    assert task["assignee_id"] is None
    assert task["label_id"] is None
    assert task["description"] is None


def test_task_links_project_assignee_and_label(api):
    project = api.make("projects")
    user = api.make("users")
    label = api.make("labels")

    task = api.make(
        "tasks",
        project_id=project["id"],
        assignee_id=user["id"],
        label_id=label["id"],
        status="in_progress",
        priority="high",
    )
    assert (task["project_id"], task["assignee_id"], task["label_id"]) == (
        project["id"],
        user["id"],
        label["id"],
    )
    assert (task["status"], task["priority"]) == ("in_progress", "high")


@pytest.mark.parametrize(
    ("field", "related"),
    [("project_id", "project"), ("assignee_id", "user"), ("label_id", "label")],
)
def test_reference_to_missing_record_returns_409(api, client, field, related):
    payload = {"project_id": api.make("projects")["id"], "title": "Task", field: 999999}
    response = client.post("/v1/tasks", json=payload)
    assert response.status_code == 409
    if IS_POSTGRES:
        assert response.json()["detail"] == f"Related {related} does not exist"


@pytest.mark.parametrize(("field", "value"), [("status", "closed"), ("priority", "urgent")])
def test_unknown_status_or_priority_returns_422(api, client, field, value):
    payload = {"project_id": api.make("projects")["id"], "title": "Task", field: value}
    response = client.post("/v1/tasks", json=payload)
    assert response.status_code == 422


def test_whitespace_only_title_returns_422(api, client):
    payload = {"project_id": api.make("projects")["id"], "title": "   "}
    assert client.post("/v1/tasks", json=payload).status_code == 422


def test_filters_by_project(api, client):
    project_a = api.make("projects")
    project_b = api.make("projects")
    tasks_of_a = [api.make("tasks", project_id=project_a["id"]) for _ in range(2)]
    api.make("tasks", project_id=project_b["id"])

    response = client.get(f"/v1/tasks?project_id={project_a['id']}")
    assert response.status_code == 200
    assert [task["id"] for task in response.json()] == [task["id"] for task in tasks_of_a]


def test_filters_by_status(api, client):
    open_task = api.make("tasks")
    done_task = api.make("tasks", status="done")

    response = client.get("/v1/tasks?status=open")
    ids = [task["id"] for task in response.json()]
    assert open_task["id"] in ids
    assert done_task["id"] not in ids


def test_filters_by_project_and_status_together(api, client):
    project = api.make("projects")
    wanted = api.make("tasks", project_id=project["id"], status="in_progress")
    api.make("tasks", project_id=project["id"], status="open")
    api.make("tasks", status="in_progress")

    response = client.get(f"/v1/tasks?project_id={project['id']}&status=in_progress")
    assert [task["id"] for task in response.json()] == [wanted["id"]]


def test_unknown_status_in_filter_returns_422(client):
    assert client.get("/v1/tasks?status=closed").status_code == 422


def test_status_can_be_changed_to_done(api, client):
    task = api.make("tasks")
    response = client.patch(f"/v1/tasks/{task['id']}", json={"status": "done"})
    assert response.status_code == 200
    patched = response.json()
    assert patched["status"] == "done"
    assert patched["created_at"] == task["created_at"]


def test_assignee_can_be_cleared_with_null(api, client):
    user = api.make("users")
    task = api.make("tasks", assignee_id=user["id"])
    response = client.patch(f"/v1/tasks/{task['id']}", json={"assignee_id": None})
    assert response.status_code == 200
    assert response.json()["assignee_id"] is None


def test_deleting_task_removes_its_comments(api, client):
    task = api.make("tasks")
    comment = api.make("comments", task_id=task["id"])

    assert client.delete(f"/v1/tasks/{task['id']}").status_code == 204
    assert client.get(f"/v1/comments/{comment['id']}").status_code == 404
