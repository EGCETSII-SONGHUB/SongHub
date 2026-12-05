import secrets
from unittest.mock import MagicMock, patch

import pytest

from app.features.songdataset.models import SongDataset
from app.features.songdataset.tests.test_integration import ROCK_ROW, _csv_bytes, _signup_and_login

pytestmark = pytest.mark.integration

PASSWORD = secrets.token_urlsafe(12)
GET = "app.features.songdataset.github_import.requests.get"
ZENODO_SYNC = "app.features.zenodo.services.ZenodoService.synchronize_dataset"
BLOB_URL = "https://github.com/owner/repo/blob/main/data/songs.csv"


def _fake_response(status=200, body=b""):
    response = MagicMock(status_code=status)
    response.iter_content.return_value = [body]
    return response


def _import_github(test_client, url=BLOB_URL):
    return test_client.post("/songdataset/import/github", json={"url": url})


@pytest.fixture
def logged_client(test_client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    _signup_and_login(test_client, "githubowner@example.com", PASSWORD)
    return test_client


def test_github_import_requires_authentication(test_client):
    response = _import_github(test_client)
    assert response.status_code in (302, 401)


@patch(GET)
def test_github_import_returns_same_payload_as_csv_upload(get_mock, logged_client):
    get_mock.return_value = _fake_response(body=_csv_bytes(ROCK_ROW))

    response = _import_github(logged_client)

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["filename"] == "songs.csv"
    assert payload["rows"] == 1
    assert "summary" in payload
    assert "status" not in payload
    assert logged_client.post("/songdataset/file/delete", json={"file": "songs.csv"}).status_code == 200


@patch(GET)
def test_github_import_rejects_csv_with_invalid_schema(get_mock, logged_client):
    get_mock.return_value = _fake_response(body=b"Artist,Track\nGorillaz,Feel Good Inc.\n")

    response = _import_github(logged_client)

    assert response.status_code == 400
    assert "Missing required columns" in response.get_json()["message"]


@patch(GET)
def test_github_import_reports_missing_file(get_mock, logged_client):
    get_mock.return_value = _fake_response(status=404)

    response = _import_github(logged_client)

    assert response.status_code == 400
    assert "not found" in response.get_json()["message"]


@patch(GET)
def test_github_import_rejects_non_github_url_without_calling_github(get_mock, logged_client):
    response = _import_github(logged_client, "https://evil.com/songs.csv")

    assert response.status_code == 400
    get_mock.assert_not_called()


@patch(GET)
def test_github_import_then_create_dataset(get_mock, logged_client, test_app):
    get_mock.return_value = _fake_response(body=_csv_bytes(ROCK_ROW))
    imported = _import_github(logged_client)
    assert imported.status_code == 200
    filename = imported.get_json()["filename"]

    with patch(ZENODO_SYNC, side_effect=RuntimeError("offline")):
        created = logged_client.post(
            "/songdataset/upload",
            data={
                "title": "GitHub Classics",
                "description": "Dataset imported from GitHub",
                "publication_type": "none",
                "filename": filename,
            },
        )

    assert created.status_code == 201
    with test_app.app_context():
        dataset = SongDataset.query.first()
        assert dataset is not None
        assert dataset.song_metadata.csv_filename == "songs.csv"
