import io
import os
import tempfile

import pytest

from fakenodo.app import app
from fakenodo.repository import init_db


@pytest.fixture
def client():
    fd, path = tempfile.mkstemp()
    os.close(fd)
    old_value = os.environ.get("FAKENODO_DB_PATH")
    os.environ["FAKENODO_DB_PATH"] = path
    init_db()

    with app.test_client() as test_client:
        yield test_client

    if old_value is None:
        os.environ.pop("FAKENODO_DB_PATH", None)
    else:
        os.environ["FAKENODO_DB_PATH"] = old_value
    if os.path.exists(path):
        os.remove(path)


def test_health_returns_json_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok", "service": "fakenodo"}


def test_full_deposition_upload_publish_and_fetch_flow(client):
    create_resp = client.post("/api/deposit/depositions", json={"metadata": {"title": "Song dataset"}})
    assert create_resp.status_code == 201
    deposition_id = create_resp.get_json()["id"]

    upload_resp = client.post(
        f"/api/deposit/depositions/{deposition_id}/files",
        data={"name": "songs.csv", "file": (io.BytesIO(b"Artist,Track\nA,B\n"), "songs.csv")},
        content_type="multipart/form-data",
    )
    assert upload_resp.status_code == 201
    assert upload_resp.get_json() == {"filename": "songs.csv"}

    publish_resp = client.post(f"/api/deposit/depositions/{deposition_id}/actions/publish")
    assert publish_resp.status_code == 202
    assert publish_resp.get_json()["doi"] == f"10.9999/fakenodo.{deposition_id}.1"

    get_resp = client.get(f"/api/deposit/depositions/{deposition_id}")
    assert get_resp.status_code == 200
    assert get_resp.get_json()["doi"] == f"10.9999/fakenodo.{deposition_id}.1"

    updated = client.put(f"/api/deposit/depositions/{deposition_id}/", json={"metadata": {"title": "Canción"}})
    assert updated.status_code == 200
    assert updated.get_json()["doi"] == get_resp.get_json()["doi"]
    assert updated.get_json()["files"] == ["songs.csv"]
    listed = client.get("/api/deposit/depositions/")
    assert listed.status_code == 200
    assert listed.get_json()[0]["metadata"] == {"title": "Canción"}


def test_missing_deposition_and_invalid_metadata_return_4xx(client):
    collection = "/api/deposit/depositions"
    assert client.get(f"{collection}/999/").status_code == 404
    assert client.put(f"{collection}/999", json={"metadata": {}}).status_code == 404
    assert client.post(collection, json=["invalid"]).status_code == 400
    assert client.put(f"{collection}/999", json={"metadata": []}).status_code == 400


def test_unknown_route_returns_json_error_instead_of_html(client):
    resp = client.post("/", json={"metadata": {"title": "Wrong path"}})
    assert resp.status_code == 404
    body = resp.get_json()
    assert body is not None
    assert body["status"] == 404


def test_create_deposition_with_empty_body_returns_json(client):
    resp = client.post("/api/deposit/depositions", data=b"", content_type="application/json")
    assert resp.status_code == 201
    assert isinstance(resp.get_json()["id"], int)


def test_get_db_path_falls_back_to_tempdir_when_data_dir_unwritable(monkeypatch):
    import fakenodo.database as db_module

    monkeypatch.delenv("FAKENODO_DB_PATH", raising=False)
    monkeypatch.setattr(db_module, "_can_create_or_write", lambda _path: False)

    assert db_module.get_db_path() == os.path.join(tempfile.gettempdir(), "fakenodo.db")
