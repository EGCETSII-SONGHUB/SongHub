import io
import secrets
from unittest.mock import patch
from zipfile import ZipFile

import pytest

from app.features.songdataset.models import SongDataset
from app.features.songdataset.tests.test_integration import ROCK_ROW, _csv_bytes, _signup_and_login

pytestmark = pytest.mark.integration

PASSWORD = secrets.token_urlsafe(12)
ZENODO_SYNC = "app.features.zenodo.services.ZenodoService.synchronize_dataset"


def _zip_bytes(files: dict[str, bytes]) -> io.BytesIO:
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    buffer.seek(0)
    return buffer


def _import_zip(test_client, buffer, filename="songs.zip"):
    return test_client.post(
        "/songdataset/import/zip",
        data={"file": (buffer, filename)},
        content_type="multipart/form-data",
    )


@pytest.fixture
def logged_client(test_client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    _signup_and_login(test_client, "zipowner@example.com", PASSWORD)
    return test_client


def test_zip_import_requires_authentication(test_client):
    response = _import_zip(test_client, _zip_bytes({"songs.csv": _csv_bytes(ROCK_ROW)}))
    assert response.status_code in (302, 401)


def test_zip_import_returns_same_payload_as_csv_upload(logged_client):
    response = _import_zip(logged_client, _zip_bytes({"data/songs.csv": _csv_bytes(ROCK_ROW)}))

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["filename"] == "songs.csv"
    assert payload["rows"] == 1
    assert "summary" in payload
    assert "status" not in payload
    # The CSV was stored in the user's temp folder, so the delete endpoint finds it
    assert logged_client.post("/songdataset/file/delete", json={"file": "songs.csv"}).status_code == 200


def test_zip_import_rejects_csv_with_invalid_schema(logged_client):
    bad_csv = b"Artist,Track\nGorillaz,Feel Good Inc.\n"
    response = _import_zip(logged_client, _zip_bytes({"songs.csv": bad_csv}))

    assert response.status_code == 400
    assert "Missing required columns" in response.get_json()["message"]


@pytest.mark.parametrize(
    "data, message",
    [
        ({}, "Please upload a .zip file"),
        ({"file": (io.BytesIO(b"not a zip"), "songs.zip")}, "not a valid ZIP"),
        ({"file": (_zip_bytes({"a.csv": b"x", "b.csv": b"y"}), "songs.zip")}, "exactly one CSV"),
    ],
)
def test_zip_import_rejects_invalid_archives(logged_client, data, message):
    response = logged_client.post("/songdataset/import/zip", data=data, content_type="multipart/form-data")

    assert response.status_code == 400
    assert message in response.get_json()["message"]


def test_zip_import_then_create_dataset(logged_client, test_app):
    imported = _import_zip(logged_client, _zip_bytes({"songs.csv": _csv_bytes(ROCK_ROW)}))
    assert imported.status_code == 200
    filename = imported.get_json()["filename"]

    with patch(ZENODO_SYNC, side_effect=RuntimeError("offline")):
        created = logged_client.post(
            "/songdataset/upload",
            data={
                "title": "Zip Classics",
                "description": "Dataset imported from a ZIP",
                "publication_type": "none",
                "filename": filename,
            },
        )

    assert created.status_code == 201
    with test_app.app_context():
        dataset = SongDataset.query.first()
        assert dataset is not None
        assert dataset.song_metadata.csv_filename == "songs.csv"
