"""Notes storage: all SQL queries live here."""


def create_table(db):
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            is_private INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    db.commit()


def to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "body": row["body"],
        "is_private": bool(row["is_private"]),
    }


def create_note(db, title, body, is_private):
    cursor = db.execute(
        "INSERT INTO notes (title, body, is_private) VALUES (?, ?, ?)",
        (title, body, is_private),
    )
    db.commit()
    return cursor.lastrowid


def list_notes(db, page, limit):
    offset = (page - 1) * limit
    rows = db.execute(
        "SELECT * FROM notes WHERE is_private = 0 ORDER BY id LIMIT ? OFFSET ?",
        (limit, offset),
    )
    return [to_dict(row) for row in rows]


def update_note(db, note_id, title, body, is_private):
    cursor = db.execute(
        "UPDATE notes SET title = ?, body = ?, is_private = ? WHERE id = ?",
        (title, body, is_private, note_id),
    )
    db.commit()
    return cursor.rowcount > 0


def search_notes(db, query):
    rows = db.execute(
        "SELECT * FROM notes WHERE is_private = 0 AND title LIKE ? ORDER BY id",
        (f"%{query}%",),
    )
    return [to_dict(row) for row in rows]
