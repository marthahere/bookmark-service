import sqlite3

from flask import Flask, g, jsonify

SCHEMA = """
CREATE TABLE IF NOT EXISTS bookmarks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    owner      TEXT NOT NULL,
    url        TEXT NOT NULL,
    url_key    TEXT NOT NULL,
    title      TEXT,
    tags       TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    UNIQUE (owner, url_key)
);
"""

def create_app(db_path="bookmarks.db"):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path

    # Create the table on startup if it doesn't exist yet
    with sqlite3.connect(db_path) as boot:
        boot.executescript(SCHEMA)

    def db():
        # One connection per request, reused if asked twice
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    @app.get("/ping")  # just to prove it runs
    def ping():
        return jsonify({"ok": True})

    return app


if __name__ == "__main__":
    create_app().run(debug=True)