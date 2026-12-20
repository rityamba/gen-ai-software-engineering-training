"""Regression and edge-case tests for bug 001."""

import pytest


def add_notes(client, *titles, is_private=False):
    for title in titles:
        response = client.post(
            "/notes", json={"title": title, "is_private": is_private}
        )
        assert response.status_code == 201


def titles_of(response):
    assert response.status_code == 200
    return [note["title"] for note in response.json]


# Change 1: list offset


def test_first_page_starts_with_first_note(client):
    add_notes(client, "Note 1", "Note 2", "Note 3")

    assert titles_of(client.get("/notes?page=1&limit=2")) == ["Note 1", "Note 2"]


def test_default_paging_returns_first_ten_notes(client):
    titles = [f"Note {number}" for number in range(1, 12)]
    add_notes(client, *titles)

    assert titles_of(client.get("/notes")) == titles[:10]


def test_last_partial_page_and_page_past_the_end(client):
    add_notes(client, "Note 1", "Note 2", "Note 3")

    assert titles_of(client.get("/notes?page=2&limit=2")) == ["Note 3"]
    assert titles_of(client.get("/notes?page=3&limit=2")) == []


def test_private_notes_do_not_take_places_on_a_page(client):
    add_notes(client, "Secret 1", is_private=True)
    add_notes(client, "Note 1")
    add_notes(client, "Secret 2", is_private=True)
    add_notes(client, "Note 2")

    assert titles_of(client.get("/notes?page=1&limit=1")) == ["Note 1"]
    assert titles_of(client.get("/notes?page=2&limit=1")) == ["Note 2"]


# Change 2: update of a missing note


@pytest.mark.parametrize("note_id", [0, 999, 2**63 - 1])
def test_update_missing_note_returns_404_and_changes_nothing(client, note_id):
    add_notes(client, "Existing")

    response = client.put(f"/notes/{note_id}", json={"title": "New title"})

    assert response.status_code == 404
    assert response.json == {"error": "note not found"}
    assert titles_of(client.get("/notes/search?q=Existing")) == ["Existing"]
    assert titles_of(client.get("/notes/search?q=New")) == []


def test_update_with_unchanged_values_succeeds(client):
    add_notes(client, "Same")

    response = client.put("/notes/1", json={"title": "Same"})

    assert response.status_code == 200
    assert response.json == {
        "id": 1,
        "title": "Same",
        "body": "",
        "is_private": False,
    }


def test_update_private_note_succeeds(client):
    add_notes(client, "Secret", is_private=True)

    response = client.put("/notes/1", json={"title": "Now public"})

    assert response.status_code == 200
    assert titles_of(client.get("/notes/search?q=Now")) == ["Now public"]


# Change 3: parameterized search


@pytest.mark.parametrize(
    "query",
    [
        "%' OR 1=1 --",
        "' OR is_private = 1 --",
        "' UNION SELECT * FROM notes --",
    ],
)
def test_search_injection_does_not_expose_private_notes(client, query):
    add_notes(client, "Public")
    add_notes(client, "Secret", is_private=True)

    response = client.get("/notes/search", query_string={"q": query})

    assert titles_of(response) == []


@pytest.mark.parametrize("query", ["'", "Bob's", '"quoted"', "; DROP TABLE notes"])
def test_search_treats_sql_characters_as_text(client, query):
    title = f"About {query} here"
    add_notes(client, title, "Other")

    response = client.get("/notes/search", query_string={"q": query})

    assert titles_of(response) == [title]
