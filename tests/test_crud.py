"""Одинаковые для всех ресурсов правила CRUD: коды ответа, валидация, 404, документация."""

import pytest

from tests.conftest import RESOURCES

EXPECTED_KEYS = {
    "users": {"id", "email", "display_name", "role", "created_at"},
    "projects": {"id", "name", "description", "created_at"},
    "labels": {"id", "name", "color"},
    "tasks": {
        "id",
        "project_id",
        "assignee_id",
        "label_id",
        "title",
        "description",
        "status",
        "priority",
        "created_at",
        "updated_at",
    },
    "comments": {"id", "task_id", "author_id", "body", "created_at"},
}

# Поле и значение, которые безопасно менять у каждого ресурса через PATCH.
UPDATES = {
    "users": ("display_name", "Renamed"),
    "projects": ("name", "Renamed"),
    "labels": ("name", "renamed-label"),
    "tasks": ("title", "Renamed"),
    "comments": ("body", "Renamed"),
}


@pytest.mark.parametrize("resource", RESOURCES)
def test_create_returns_201_and_all_fields(api, resource):
    item = api.make(resource)
    assert isinstance(item["id"], int)
    assert set(item) == EXPECTED_KEYS[resource]


@pytest.mark.parametrize("resource", RESOURCES)
def test_get_returns_created_resource(api, client, resource):
    item = api.make(resource)
    response = client.get(f"/v1/{resource}/{item['id']}")
    assert response.status_code == 200
    assert response.json() == item


@pytest.mark.parametrize("resource", RESOURCES)
def test_list_returns_resources_in_creation_order(api, client, resource):
    first = api.make(resource)
    second = api.make(resource)
    response = client.get(f"/v1/{resource}")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()][-2:] == [first["id"], second["id"]]


@pytest.mark.parametrize("resource", RESOURCES)
def test_patch_changes_only_sent_fields(api, client, resource):
    item = api.make(resource)
    field, value = UPDATES[resource]
    response = client.patch(f"/v1/{resource}/{item['id']}", json={field: value})
    assert response.status_code == 200
    patched = response.json()
    assert patched[field] == value

    def untouched(data):
        return {key: value_ for key, value_ in data.items() if key not in (field, "updated_at")}

    assert untouched(patched) == untouched(item)


@pytest.mark.parametrize("resource", RESOURCES)
def test_patch_with_empty_body_changes_nothing(api, client, resource):
    item = api.make(resource)
    response = client.patch(f"/v1/{resource}/{item['id']}", json={})
    assert response.status_code == 200
    assert response.json() == item


@pytest.mark.parametrize("resource", RESOURCES)
def test_delete_returns_204_without_body_and_removes_resource(api, client, resource):
    item = api.make(resource)
    response = client.delete(f"/v1/{resource}/{item['id']}")
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/v1/{resource}/{item['id']}").status_code == 404


@pytest.mark.parametrize("resource", RESOURCES)
@pytest.mark.parametrize("field", ["id", "created_at", "unknown_field"])
def test_create_rejects_service_and_unknown_fields(api, client, resource, field):
    response = client.post(f"/v1/{resource}", json={**api.payload(resource), field: 1})
    assert response.status_code == 422


@pytest.mark.parametrize("resource", RESOURCES)
def test_create_rejects_empty_body(client, resource):
    response = client.post(f"/v1/{resource}", json={})
    assert response.status_code == 422


@pytest.mark.parametrize("resource", RESOURCES)
def test_id_must_be_an_integer(client, resource):
    response = client.get(f"/v1/{resource}/not-a-number")
    assert response.status_code == 422


@pytest.mark.parametrize("resource", RESOURCES)
def test_get_missing_returns_404(client, resource):
    response = client.get(f"/v1/{resource}/999999")
    assert response.status_code == 404


@pytest.mark.parametrize("resource", RESOURCES)
def test_patch_missing_returns_404(api, client, resource):
    field, value = UPDATES[resource]
    response = client.patch(f"/v1/{resource}/999999", json={field: value})
    assert response.status_code == 404


@pytest.mark.parametrize("resource", RESOURCES)
def test_delete_missing_returns_404(client, resource):
    response = client.delete(f"/v1/{resource}/999999")
    assert response.status_code == 404


def test_interactive_docs_and_openapi_are_available(client):
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert {f"/v1/{resource}" for resource in RESOURCES} <= set(paths)
    assert "/health" in paths
