import json
import sqlite3
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException

MAX_URL_LENGTH = 2048
MAX_TITLE_LENGTH = 200
MAX_TAGS = 10
MAX_TAG_LENGTH = 30
ALLOWED_FIELDS = ["url", "title", "tags"]

def check_url(url):
    # Type has to be checked first or .strip() crashes on numbers
    if not isinstance(url, str):
        return "must be a string"

    url = url.strip()
    if url == "":
        return "must not be empty"
    if len(url) > MAX_URL_LENGTH:
        return f"must be at most {MAX_URL_LENGTH} characters"
    if any(c.isspace() for c in url):
        return "must not contain spaces"

    try:
        parts = urlsplit(url)
        parts.port  # Throws on a bad port like :99999
    except ValueError:
        return "is not a valid URL"

    if parts.scheme not in ("http", "https"):
        return "must start with http:// or https://"
    if not parts.hostname:
        return "must include a website name, like example.com"
    return None

def make_url_key(url):
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    host = parts.hostname.lower()
    if ":" in host:  # ipv6 addresses need their brackets back
        host = f"[{host}]"

    # :80 and :443 are the defaults so they don't change the page
    port = parts.port
    if port and not (scheme == "http" and port == 80) and not (scheme == "https" and port == 443):
        host = f"{host}:{port}"

    path = parts.path.rstrip("/") or "/"
    # no fragment (the #part), it never changes which page you get
    return urlunsplit((scheme, host, path, parts.query, ""))

def validate_bookmark(body):
    errors = []

    if not isinstance(body, dict):
        return [{"field": "body", "message": "must be a JSON object"}]

    for key in body:
        if key not in ALLOWED_FIELDS:
            errors.append({"field": key, "message": "is not a known field (use url, title, or tags)"})

    if "url" not in body:
        errors.append({"field": "url", "message": "is required"})
    else:
        problem = check_url(body["url"])
        if problem:
            errors.append({"field": "url", "message": problem})

    if "title" in body:
        title = body["title"]
        if not isinstance(title, str):
            errors.append({"field": "title", "message": "must be a string"})
        elif len(title) > MAX_TITLE_LENGTH:
            errors.append({"field": "title", "message": f"must be at most {MAX_TITLE_LENGTH} characters"})

    if "tags" in body:
        tags = body["tags"]
        if not isinstance(tags, list):
            errors.append({"field": "tags", "message": "must be a list of strings"})
        elif len(tags) > MAX_TAGS:
            errors.append({"field": "tags", "message": f"must have at most {MAX_TAGS} items"})
        else:
            for tag in tags:
                if not isinstance(tag, str) or tag.strip() == "" or len(tag) > MAX_TAG_LENGTH:
                    errors.append({"field": "tags", "message": f"every tag must be a string of 1 to {MAX_TAG_LENGTH} characters"})
                    break

    return errors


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
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

    # Create the table on startup if it doesn't exist yet
    with sqlite3.connect(db_path) as boot:
        boot.executescript(SCHEMA)

    def db():
        # One connection per request, reused if asked twice
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
        return g.db


    @app.errorhandler(HTTPException)
    def handle_http_error(e):
        return jsonify({"errors": [{"field": "request", "message": e.description}]}), e.code
    
    @app.teardown_appcontext
    def close_db(_):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    @app.get("/ping")  # just to prove it runs
    def ping():
        return jsonify({"ok": True})

    @app.post("/bookmarks")
    def create_bookmark():
        owner = request.headers.get("X-User-Id", "")

        try:
            body = json.loads(request.get_data())
        except (ValueError, RecursionError):
            return jsonify({"errors": [{"field": "body", "message": "must be valid JSON"}]}), 400

        errors = validate_bookmark(body)
        if owner == "" or len(owner) > 64:
            errors.insert(0, {"field": "X-User-Id", "message": "header is required (max 64 characters)"})
        if errors:
            return jsonify({"errors": errors}), 400

        url = body["url"].strip()
        title = body.get("title")
        tags = body.get("tags", [])
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")

        url_key = make_url_key(url)
        conn = db()

        try:
            conn.execute(
                "INSERT INTO bookmarks (owner, url, url_key, title, tags, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (owner, url, url_key, title, json.dumps(tags), now),
            )
            conn.commit()
            status = 201
        except sqlite3.IntegrityError:
            conn.rollback()
            status = 200  # already saved, we just return the old one

        row = conn.execute(
            "SELECT * FROM bookmarks WHERE owner = ? AND url_key = ?", (owner, url_key)
        ).fetchone()

        return jsonify({
            "id": row["id"],
            "url": row["url"],
            "title": row["title"],
            "tags": json.loads(row["tags"]),
            "created_at": row["created_at"],
        }), status
    
    return app


if __name__ == "__main__":
    create_app().run(debug=True)