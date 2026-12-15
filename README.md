# Bookmark Service

A small API for saving bookmarks, made with Flask and SQLite. Bad input gets a 400 that names the field, never a 500.

## Run it

    pip install -r requirements.txt
    python app.py

Send an `X-User-Id` header with every request (like `X-User-Id: ana`) so it knows whose bookmarks to use.

## Endpoints

| Method | Path | Status codes |
|---|---|---|
| POST | `/bookmarks` | 201 new, 200 already saved, 400 bad input |
| GET | `/bookmarks` | 200, 400 bad limit/offset |
| GET | `/bookmarks/<id>` | 200, 400 bad id, 404 not found |
| DELETE | `/bookmarks/<id>` | 204, 400 bad id, 404 not found |

A bookmark needs a `url`. `title` and `tags` are optional.

## How repeats are recognized

A repeat is the same user saving the same URL after it's cleaned up: lowercase the scheme and host, drop the `#part`, drop `:80` and `:443`, and ignore a trailing slash. So `HTTPS://Example.com/a/#top` and `https://example.com/a` are one bookmark.

I did it this way so `example.com/a` and `example.com/a/` don't end up as two rows. The table also has a unique rule on user + cleaned URL so the database blocks duplicates even if two requests arrive at once. A repeat returns the original bookmark with a 200.