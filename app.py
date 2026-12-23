import os
import sqlite3
from contextlib import closing

from flask import Flask, jsonify, request

SEED = [
    ("Ananya Iyer", "Product manager", 1),
    ("Rahul Menon", "Backend developer", 1),
    ("Priya Sharma", "UI designer", 0),
    ("Arjun Nair", "Frontend developer", 1),
    ("Fatima Khan", "QA engineer", 0),
    ("David Joseph", "DevOps engineer", 1),
]


def create_app(db_path=None):
    app = Flask(__name__, static_folder="static")
    db_path = db_path or os.environ.get("DB_PATH", os.path.join(app.root_path, "team.db"))

    def connect():
        conn = sqlite3.connect(db_path, timeout=5)
        conn.row_factory = sqlite3.Row
        return closing(conn)

    def as_dict(row):
        return {**dict(row), "available": bool(row["available"])}

    with connect() as db, db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS members (
                 id INTEGER PRIMARY KEY,
                 name TEXT NOT NULL,
                 role TEXT NOT NULL,
                 available INTEGER NOT NULL CHECK (available IN (0, 1)))"""
        )
        columns = {r["name"] for r in db.execute("PRAGMA table_info(members)")}
        for column in ("email", "phone", "note"):  # also upgrades an older database
            if column not in columns:
                db.execute(f"ALTER TABLE members ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
        # Seed only an empty table, so restarts keep saved states.
        if db.execute("SELECT COUNT(*) FROM members").fetchone()[0] == 0:
            db.executemany("INSERT INTO members (name, role, available) VALUES (?, ?, ?)", SEED)

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/members")
    def list_members():
        with connect() as db:
            rows = db.execute("SELECT * FROM members ORDER BY id").fetchall()
        return jsonify([as_dict(r) for r in rows])

    limits = {"name": 60, "role": 60, "email": 100, "phone": 20, "note": 140}

    def read_fields(creating):
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return None, "Send a JSON object"
        fields = {}
        for key, limit in limits.items():
            if key in body:
                if not isinstance(body[key], str) or len(body[key].strip()) > limit:
                    return None, f"{key} must be text of up to {limit} characters"
                fields[key] = body[key].strip()
        if "available" in body:
            if not isinstance(body["available"], bool):
                return None, "available must be true or false"
            fields["available"] = int(body["available"])
        for key in ("name", "role"):
            if (creating or key in fields) and not fields.get(key):
                return None, f"{key} is required"
        if not fields:
            return None, "Nothing to change"
        return fields, None

    @app.before_request
    def demo_failure():  # FAIL_PATCH=1 makes every change fail
        if os.environ.get("FAIL_PATCH") == "1" and request.method != "GET":
            return jsonify(error="Simulated server failure"), 500

    @app.post("/members")
    def add_member():
        fields, problem = read_fields(creating=True)
        if problem:
            return jsonify(error=problem), 400
        fields.setdefault("available", 1)
        # Column names come only from the fixed list above; values are parameters.
        sql = f"INSERT INTO members ({', '.join(fields)}) VALUES ({', '.join('?' * len(fields))})"
        with connect() as db, db:
            new_id = db.execute(sql, list(fields.values())).lastrowid
            row = db.execute("SELECT * FROM members WHERE id = ?", (new_id,)).fetchone()
        return jsonify(as_dict(row)), 201

    @app.patch("/members/<int:member_id>")
    def update_member(member_id):
        fields, problem = read_fields(creating=False)
        if problem:
            return jsonify(error=problem), 400
        sql = f"UPDATE members SET {', '.join(k + ' = ?' for k in fields)} WHERE id = ?"
        with connect() as db, db:
            db.execute(sql, [*fields.values(), member_id])
            row = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
        if row is None:
            return jsonify(error="Member not found"), 404
        return jsonify(as_dict(row))

    @app.delete("/members/<int:member_id>")
    def delete_member(member_id):
        with connect() as db, db:
            found = db.execute("DELETE FROM members WHERE id = ?", (member_id,)).rowcount
        return ("", 204) if found else (jsonify(error="Member not found"), 404)

    @app.after_request
    def no_cache(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    return app


if __name__ == "__main__":
    create_app().run(port=int(os.environ.get("PORT", 5000)))
