from app import create_app

headers = {"X-User-Id": "ana"}

def make_client(tmp_path):
    app = create_app(str(tmp_path / "test.db"))
    return app.test_client()

def test_empty_url_gives_400(tmp_path):
    client = make_client(tmp_path)
    r = client.post("/bookmarks", json={"url": ""}, headers=headers)
    assert r.status_code == 400
    assert r.get_json()["errors"][0]["field"] == "url"

def test_number_url_gives_400(tmp_path):
    client = make_client(tmp_path)
    r = client.post("/bookmarks", json={"url": 42}, headers=headers)
    assert r.status_code == 400

def test_missing_url_gives_400(tmp_path):
    client = make_client(tmp_path)
    r = client.post("/bookmarks", json={}, headers=headers)
    assert r.status_code == 400

def test_long_url_gives_400(tmp_path):
    client = make_client(tmp_path)
    r = client.post("/bookmarks", json={"url": "https://a.com/" + "a" * 2100}, headers=headers)
    assert r.status_code == 400

def test_not_json_gives_400(tmp_path):
    client = make_client(tmp_path)
    r = client.post("/bookmarks", data="hello", headers=headers)
    assert r.status_code == 400

def test_same_bookmark_twice_leaves_one_row(tmp_path):
    client = make_client(tmp_path)
    first = client.post("/bookmarks", json={"url": "https://example.com/a"}, headers=headers)
    second = client.post("/bookmarks", json={"url": "https://example.com/a"}, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.get_json()["id"] == second.get_json()["id"]

    listed = client.get("/bookmarks", headers=headers).get_json()
    assert len(listed["items"]) == 1

def test_half_character_in_title_gives_400(tmp_path):
    client = make_client(tmp_path)
    r = client.post("/bookmarks", data='{"url": "https://a.com", "title": "\\ud800"}', headers=headers)
    assert r.status_code == 400
    assert r.get_json()["errors"][0]["field"] == "title"

def test_half_character_in_url_gives_400(tmp_path):
    client = make_client(tmp_path)
    r = client.post("/bookmarks", data='{"url": "https://a.com/\\ud800"}', headers=headers)
    assert r.status_code == 400
    assert r.get_json()["errors"][0]["field"] == "url"