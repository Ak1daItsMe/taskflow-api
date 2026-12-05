def test_description_is_optional(api):
    assert api.make("projects")["description"] is None
    assert api.make("projects", description="Course project")["description"] == "Course project"


def test_deleting_project_removes_its_tasks_and_comments(api, client):
    user = api.make("users")
    task = api.make("tasks")
    comment = api.make("comments", task_id=task["id"], author_id=user["id"])
    other_task = api.make("tasks")

    assert client.delete(f"/v1/projects/{task['project_id']}").status_code == 204
    assert client.get(f"/v1/tasks/{task['id']}").status_code == 404
    assert client.get(f"/v1/comments/{comment['id']}").status_code == 404
    assert client.get(f"/v1/tasks/{other_task['id']}").status_code == 200


def test_whitespace_only_name_returns_422(client):
    response = client.post("/v1/projects", json={"name": "  "})
    assert response.status_code == 422
