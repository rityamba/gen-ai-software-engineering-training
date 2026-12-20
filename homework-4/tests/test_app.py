import pytest


def test_create_note(client):
    response = client.post("/notes", json={"title": "Groceries", "body": "Milk"})

    assert response.status_code == 201
    assert response.json == {
        "id": 1,
        "title": "Groceries",
        "body": "Milk",
        "is_private": False,
    }


@pytest.mark.parametrize(
    "payload",
    [
        {},
        [],
        {"title": ""},
        {"title": "x" * 201},
        {"title": "Note", "body": 1},
        {"title": "Note", "is_private": "yes"},
    ],
)
def test_create_note_rejects_invalid_body(client, payload):
    assert client.post("/notes", json=payload).status_code == 400


@pytest.mark.parametrize(
    "params", ["page=0", "page=abc", "limit=0", "limit=-1", "limit=101"]
)
def test_list_rejects_invalid_paging(client, params):
    assert client.get(f"/notes?{params}").status_code == 400


def test_update_note(client):
    client.post("/notes", json={"title": "Old title"})

    response = client.put("/notes/1", json={"title": "New title"})

    assert response.status_code == 200
    found = client.get("/notes/search?q=New").json
    assert [note["title"] for note in found] == ["New title"]


def test_search_finds_public_notes_by_title(client):
    client.post("/notes", json={"title": "Work plan"})
    client.post("/notes", json={"title": "Groceries"})
    client.post("/notes", json={"title": "Secret plan", "is_private": True})

    found = client.get("/notes/search?q=plan").json

    assert [note["title"] for note in found] == ["Work plan"]


def test_search_rejects_empty_query(client):
    assert client.get("/notes/search?q=").status_code == 400
