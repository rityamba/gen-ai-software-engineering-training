"""Notes API: HTTP routes and input validation.

Single-user app without accounts, meant to run on localhost only.
Private notes must never appear in the list or in search results.
"""

import os
import sqlite3

from flask import Flask, abort, current_app, g, jsonify, request

import notes

MAX_TITLE_LENGTH = 200
MAX_BODY_LENGTH = 10_000
MAX_QUERY_LENGTH = 200
MAX_PAGE = 1_000_000
MAX_LIMIT = 100
MAX_NOTE_ID = 2**63 - 1  # largest SQLite integer


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def read_int_arg(name, default, maximum):
    raw = request.args.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        abort(400, f"{name} must be an integer")
    if not 1 <= value <= maximum:
        abort(400, f"{name} must be between 1 and {maximum}")
    return value


def read_note():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, "request body must be a JSON object")

    title = data.get("title")
    body = data.get("body", "")
    is_private = data.get("is_private", False)

    if not isinstance(title, str) or not title.strip():
        abort(400, "title must be a non-empty string")
    if len(title) > MAX_TITLE_LENGTH:
        abort(400, f"title must be at most {MAX_TITLE_LENGTH} characters")
    if not isinstance(body, str) or len(body) > MAX_BODY_LENGTH:
        abort(400, f"body must be a string of at most {MAX_BODY_LENGTH} characters")
    if not isinstance(is_private, bool):
        abort(400, "is_private must be true or false")

    return {"title": title, "body": body, "is_private": is_private}


def create_app(database="notes.db"):
    app = Flask(__name__)
    app.config["DATABASE"] = database

    with app.app_context():
        notes.create_table(get_db())

    @app.teardown_appcontext
    def close_db(_error):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.errorhandler(400)
    @app.errorhandler(404)
    def handle_error(error):
        return jsonify(error=error.description), error.code

    @app.post("/notes")
    def create_note():
        note = read_note()
        note_id = notes.create_note(get_db(), **note)
        return jsonify(id=note_id, **note), 201

    @app.get("/notes")
    def list_notes():
        page = read_int_arg("page", default=1, maximum=MAX_PAGE)
        limit = read_int_arg("limit", default=10, maximum=MAX_LIMIT)
        return jsonify(notes.list_notes(get_db(), page, limit))

    @app.put(f"/notes/<int(max={MAX_NOTE_ID}):note_id>")
    def update_note(note_id):
        note = read_note()
        if not notes.update_note(get_db(), note_id, **note):
            abort(404, "note not found")
        return jsonify(id=note_id, **note)

    @app.get("/notes/search")
    def search_notes():
        query = request.args.get("q", "")
        if not query.strip():
            abort(400, "q must not be empty")
        if len(query) > MAX_QUERY_LENGTH:
            abort(400, f"q must be at most {MAX_QUERY_LENGTH} characters")
        return jsonify(notes.search_notes(get_db(), query))

    return app


if __name__ == "__main__":
    create_app(os.environ.get("NOTES_DB", "notes.db")).run(
        host="127.0.0.1", port=int(os.environ.get("PORT", "5050"))
    )
