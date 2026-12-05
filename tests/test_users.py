import pytest


def test_new_user_gets_default_role(api):
    assert api.make("users")["role"] == "operator"


def test_admin_role_is_accepted(api):
    assert api.make("users", role="admin")["role"] == "admin"


def test_duplicate_email_returns_409(api, client):
    api.make("users", email="ivan@example.com")
    response = client.post("/v1/users", json={"email": "ivan@example.com", "display_name": "Copy"})
    assert response.status_code == 409
    assert response.json()["detail"] == "User with this email already exists"


@pytest.mark.parametrize("email", ["not-an-email", "ivan@", "@example.com", ""])
def test_invalid_email_returns_422(client, email):
    response = client.post("/v1/users", json={"email": email, "display_name": "Ivan"})
    assert response.status_code == 422


def test_unknown_role_returns_422(client):
    response = client.post(
        "/v1/users", json={"email": "ivan@example.com", "display_name": "Ivan", "role": "root"}
    )
    assert response.status_code == 422


def test_whitespace_only_display_name_returns_422(client):
    response = client.post("/v1/users", json={"email": "ivan@example.com", "display_name": "   "})
    assert response.status_code == 422


def test_user_with_comments_cannot_be_deleted(api, client):
    user = api.make("users")
    task = api.make("tasks")
    api.make("comments", task_id=task["id"], author_id=user["id"])

    response = client.delete(f"/v1/users/{user['id']}")
    assert response.status_code == 409
    assert client.get(f"/v1/users/{user['id']}").status_code == 200


def test_deleting_assignee_keeps_task_but_clears_assignee(api, client):
    user = api.make("users")
    task = api.make("tasks", assignee_id=user["id"])

    assert client.delete(f"/v1/users/{user['id']}").status_code == 204
    response = client.get(f"/v1/tasks/{task['id']}")
    assert response.status_code == 200
    assert response.json()["assignee_id"] is None
