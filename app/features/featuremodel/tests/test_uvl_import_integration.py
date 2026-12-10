"""HTTP tests for the UVL import endpoints (#182) and flamapy validation of uploads."""

import io
from unittest.mock import MagicMock, patch
from zipfile import ZipFile

import pytest

from app.features.dataset.tests.test_integration import _signup

pytestmark = pytest.mark.integration

VALID_UVL = b"features\n    Root\n        optional\n            A\n"
INVALID_UVL = b"this is not a feature model {{{\n"
GET = "app.features.featuremodel.uvl_import.requests.get"


def _zip(files: dict[str, bytes]) -> io.BytesIO:
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    buffer.seek(0)
    return buffer


@pytest.fixture
def logged_client(test_client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    _signup(test_client, email="uvlimport@example.com")
    return test_client


def _import_zip(client, buffer, filename="models.zip"):
    return client.post("/dataset/import/zip", data={"file": (buffer, filename)}, content_type="multipart/form-data")


def test_dropzone_upload_rejects_uvl_that_flamapy_cannot_read(logged_client):
    response = logged_client.post(
        "/dataset/file/upload",
        data={"file": (io.BytesIO(INVALID_UVL), "broken.uvl")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert response.get_json()["message"].startswith("UVL not valid")


def test_zip_import_requires_login(test_client):
    response = _import_zip(test_client, _zip({"a.uvl": VALID_UVL}))
    assert response.status_code in (302, 401)


def test_zip_import_lists_imported_and_rejected_files(logged_client):
    archive = _zip({"a.uvl": VALID_UVL, "models/b.uvl": VALID_UVL, "broken.uvl": INVALID_UVL, "notes.txt": b"hi"})
    response = _import_zip(logged_client, archive)

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["imported"] == ["a.uvl", "b.uvl"]
    reasons = {item["file"]: item["reason"] for item in payload["rejected"]}
    assert reasons["notes.txt"] == "Not a .uvl file"
    assert reasons["broken.uvl"].startswith("UVL not valid")
    # Imported files live in the temp folder, so the normal delete endpoint finds them
    assert logged_client.post("/dataset/file/delete", json={"file": "a.uvl"}).status_code == 200


def test_zip_import_blocks_zip_slip(logged_client, tmp_path):
    response = _import_zip(logged_client, _zip({"../../evil.uvl": VALID_UVL}))

    assert response.status_code == 400
    assert "zip slip" in response.get_json()["rejected"][0]["reason"]
    assert not (tmp_path / "evil.uvl").exists()


@pytest.mark.parametrize(
    "data, message",
    [
        ({}, "Please upload a .zip file"),
        ({"file": (io.BytesIO(b"not a zip"), "models.zip")}, "not a valid ZIP"),
    ],
)
def test_zip_import_rejects_invalid_archives(logged_client, data, message):
    response = logged_client.post("/dataset/import/zip", data=data, content_type="multipart/form-data")
    assert response.status_code == 400
    assert message in response.get_json()["message"]


def test_github_import_downloads_the_repository_zip(logged_client):
    zipball = _zip({"owner-repo-sha/models/a.uvl": VALID_UVL, "owner-repo-sha/README.md": b"hi"}).getvalue()
    fake = MagicMock(status_code=200)
    fake.iter_content.return_value = [zipball]

    with patch(GET, return_value=fake):
        response = logged_client.post(
            "/dataset/import/github", json={"url": "https://github.com/owner/repo/tree/main/models"}
        )

    assert response.status_code == 200
    assert response.get_json()["imported"] == ["a.uvl"]


def test_github_import_rejects_bad_urls(logged_client):
    response = logged_client.post("/dataset/import/github", json={"url": "https://example.com/x"})
    assert response.status_code == 400
    assert "public GitHub repository" in response.get_json()["message"]
