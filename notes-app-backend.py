"""
Notes Management System - Backend API
Flask + SQLite REST API
"""

import sqlite3
import uuid
import os
from datetime import datetime, timezone
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

DB_PATH = os.path.join(os.path.dirname(__file__), "notes.db")


# ─── Database ────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS notes (
                id          TEXT PRIMARY KEY,
                title       TEXT NOT NULL,
                content     TEXT NOT NULL DEFAULT '',
                pinned      INTEGER NOT NULL DEFAULT 0,
                tags        TEXT NOT NULL DEFAULT '',
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts
                USING fts5(id UNINDEXED, title, content, content=notes, content_rowid=rowid);

            CREATE TRIGGER IF NOT EXISTS notes_ai AFTER INSERT ON notes BEGIN
                INSERT INTO notes_fts(rowid, id, title, content)
                VALUES (new.rowid, new.id, new.title, new.content);
            END;

            CREATE TRIGGER IF NOT EXISTS notes_au AFTER UPDATE ON notes BEGIN
                INSERT INTO notes_fts(notes_fts, rowid, id, title, content)
                VALUES ('delete', old.rowid, old.id, old.title, old.content);
                INSERT INTO notes_fts(rowid, id, title, content)
                VALUES (new.rowid, new.id, new.title, new.content);
            END;

            CREATE TRIGGER IF NOT EXISTS notes_ad AFTER DELETE ON notes BEGIN
                INSERT INTO notes_fts(notes_fts, rowid, id, title, content)
                VALUES ('delete', old.rowid, old.id, old.title, old.content);
            END;
        """)
    print(f"Database initialized at {DB_PATH}")


def row_to_dict(row):
    d = dict(row)
    d["pinned"] = bool(d["pinned"])
    d["tags"] = [t.strip() for t in d["tags"].split(",") if t.strip()] if d["tags"] else []
    return d


def now_iso():
    return datetime.now(timezone.utc).isoformat()


# ─── Validation ──────────────────────────────────────────────────────────────

def validate_note(data, require_title=True):
    errors = {}
    title = data.get("title", "").strip() if data.get("title") is not None else ""

    if require_title and not title:
        errors["title"] = "Title must not be empty."
    elif title and len(title) > 200:
        errors["title"] = "Title must be 200 characters or fewer."

    content = data.get("content", "")
    if content and len(content) > 50000:
        errors["content"] = "Content must be 50,000 characters or fewer."

    tags = data.get("tags", [])
    if not isinstance(tags, list):
        errors["tags"] = "Tags must be an array."
    elif len(tags) > 10:
        errors["tags"] = "Maximum 10 tags allowed."

    return errors


# ─── Routes ──────────────────────────────────────────────────────────────────

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Resource not found"}), 404


@app.errorhandler(500)
def server_error(e):
    return jsonify({"error": "Internal server error"}), 500


# GET /api/notes  — list all notes (optional ?q=search&tag=tag&pinned=1)
@app.route("/api/notes", methods=["GET"])
def list_notes():
    q = request.args.get("q", "").strip()
    tag = request.args.get("tag", "").strip()
    pinned_only = request.args.get("pinned", "").lower() in ("1", "true")

    with get_db() as conn:
        if q:
            # FTS search
            rows = conn.execute("""
                SELECT n.*
                FROM notes n
                JOIN notes_fts f ON n.id = f.id
                WHERE notes_fts MATCH ?
                ORDER BY n.pinned DESC, n.updated_at DESC
            """, (q,)).fetchall()
        else:
            rows = conn.execute("""
                SELECT * FROM notes
                ORDER BY pinned DESC, updated_at DESC
            """).fetchall()

    notes = [row_to_dict(r) for r in rows]

    # Filter by tag (post-query, tags stored as CSV)
    if tag:
        notes = [n for n in notes if tag.lower() in [t.lower() for t in n["tags"]]]

    if pinned_only:
        notes = [n for n in notes if n["pinned"]]

    return jsonify({"notes": notes, "total": len(notes)})


# POST /api/notes — create note
@app.route("/api/notes", methods=["POST"])
def create_note():
    data = request.get_json(silent=True) or {}
    errors = validate_note(data)
    if errors:
        return jsonify({"errors": errors}), 422

    note_id = str(uuid.uuid4())
    ts = now_iso()
    title = data["title"].strip()
    content = data.get("content", "").strip()
    pinned = bool(data.get("pinned", False))
    tags = ",".join(str(t).strip() for t in data.get("tags", []) if str(t).strip())

    with get_db() as conn:
        conn.execute("""
            INSERT INTO notes (id, title, content, pinned, tags, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (note_id, title, content, int(pinned), tags, ts, ts))
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()

    return jsonify(row_to_dict(row)), 201


# GET /api/notes/:id — get single note
@app.route("/api/notes/<note_id>", methods=["GET"])
def get_note(note_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    if not row:
        return jsonify({"error": "Note not found"}), 404
    return jsonify(row_to_dict(row))


# PUT /api/notes/:id — update note
@app.route("/api/notes/<note_id>", methods=["PUT"])
def update_note(note_id):
    with get_db() as conn:
        existing = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Note not found"}), 404

        data = request.get_json(silent=True) or {}
        errors = validate_note(data)
        if errors:
            return jsonify({"errors": errors}), 422

        title = data.get("title", existing["title"]).strip()
        content = data.get("content", existing["content"])
        pinned = bool(data.get("pinned", existing["pinned"]))
        tags_input = data.get("tags")
        if tags_input is None:
            tags = existing["tags"]
        else:
            tags = ",".join(str(t).strip() for t in tags_input if str(t).strip())
        ts = now_iso()

        conn.execute("""
            UPDATE notes SET title=?, content=?, pinned=?, tags=?, updated_at=?
            WHERE id=?
        """, (title, content, int(pinned), tags, ts, note_id))
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()

    return jsonify(row_to_dict(row))


# PATCH /api/notes/:id/pin — toggle pin
@app.route("/api/notes/<note_id>/pin", methods=["PATCH"])
def toggle_pin(note_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        if not row:
            return jsonify({"error": "Note not found"}), 404
        new_pinned = 0 if row["pinned"] else 1
        conn.execute("UPDATE notes SET pinned=?, updated_at=? WHERE id=?",
                     (new_pinned, now_iso(), note_id))
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    return jsonify(row_to_dict(row))


# DELETE /api/notes/:id — delete note
@app.route("/api/notes/<note_id>", methods=["DELETE"])
def delete_note(note_id):
    with get_db() as conn:
        row = conn.execute("SELECT id FROM notes WHERE id = ?", (note_id,)).fetchone()
        if not row:
            return jsonify({"error": "Note not found"}), 404
        conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    return jsonify({"message": "Note deleted successfully"}), 200


# GET /api/tags — list all unique tags
@app.route("/api/tags", methods=["GET"])
def list_tags():
    with get_db() as conn:
        rows = conn.execute("SELECT tags FROM notes WHERE tags != ''").fetchall()
    all_tags = set()
    for row in rows:
        for t in row["tags"].split(","):
            t = t.strip()
            if t:
                all_tags.add(t)
    return jsonify({"tags": sorted(all_tags)})


# GET /api/health
@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "timestamp": now_iso()})


# ─── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)
