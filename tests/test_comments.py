import pytest

from tests.conftest import IS_POSTGRES


def test_filters_by_task(api, client):
    task_a = api.make("tasks")
    task_b = api.make("tasks")
    comment_a = api.make("comments", task_id=task_a["id"])
    api.make("comments", task_id=task_b["id"])

    response = client.get(f"/v1/comments?task_id={task_a['id']}")
    assert response.status_code == 200
    assert [comment["id"] for comment in response.json()] == [comment_a["id"]]


@pytest.mark.parametrize(("field", "related"), [("task_id", "task"), ("author_id", "user")])
def test_reference_to_missing_record_returns_409(api, client, field, related):
    payload = {
        "task_id": api.make("tasks")["id"],
        "author_id": api.make("users")["id"],
        "body": "Text",
        field: 999999,
    }
    response = client.post("/v1/comments", json=payload)
    assert response.status_code == 409
    if IS_POSTGRES:
        assert response.json()["detail"] == f"Related {related} does not exist"


@pytest.mark.parametrize("body", ["", "   ", "\n\t"])
def test_empty_body_returns_422(api, client, body):
    payload = {
        "task_id": api.make("tasks")["id"],
        "author_id": api.make("users")["id"],
        "body": body,
    }
    assert client.post("/v1/comments", json=payload).status_code == 422


def test_body_can_be_edited(api, client):
    comment = api.make("comments")
    response = client.patch(f"/v1/comments/{comment['id']}", json={"body": "Edited"})
    assert response.status_code == 200
    assert response.json()["body"] == "Edited"
