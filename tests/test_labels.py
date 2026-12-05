import pytest


def test_color_defaults_to_grey(api):
    assert api.make("labels")["color"] == "#6b7280"


def test_custom_color_is_stored(api):
    assert api.make("labels", color="#FFAA00")["color"] == "#FFAA00"


@pytest.mark.parametrize("color", ["FFAA00", "#FFAA", "#ffaa00ff", "red"])
def test_invalid_color_returns_422(client, color):
    response = client.post("/v1/labels", json={"name": "bug", "color": color})
    assert response.status_code == 422


def test_duplicate_name_returns_409(api, client):
    api.make("labels", name="bug")
    response = client.post("/v1/labels", json={"name": "bug"})
    assert response.status_code == 409
    assert response.json()["detail"] == "Label with this name already exists"


def test_deleting_label_clears_it_on_tasks(api, client):
    label = api.make("labels")
    task = api.make("tasks", label_id=label["id"])

    assert client.delete(f"/v1/labels/{label['id']}").status_code == 204
    response = client.get(f"/v1/tasks/{task['id']}")
    assert response.status_code == 200
    assert response.json()["label_id"] is None
