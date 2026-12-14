"""Unit tests for the UVL ZIP/GitHub importer (#182): valid, invalid and malicious archives."""

import io
from unittest.mock import MagicMock, patch
from zipfile import ZipFile

import pytest
import requests

from app.features.featuremodel import uvl_import
from app.features.featuremodel.uvl_import import (
    UVLImportError,
    download_github_zip,
    extract_uvl_files,
    parse_github_url,
)

pytestmark = pytest.mark.unit

UVL = b"features\n    Root\n"
GET = "app.features.featuremodel.uvl_import.requests.get"


def _zip_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def _reasons(rejected):
    return {item["file"]: item["reason"] for item in rejected}


# --- valid ZIPs -------------------------------------------------------------


def test_extracts_every_uvl_inside_folders():
    accepted, rejected = extract_uvl_files(_zip_bytes({"a.uvl": UVL, "models/b.UVL": UVL}))
    assert accepted == [("a.uvl", UVL), ("b.UVL", UVL)]
    assert rejected == []


def test_ignores_folders_macos_metadata_and_hidden_files():
    data = _zip_bytes({"models/": b"", "__MACOSX/._a.uvl": b"x", ".hidden.uvl": b"x", "a.uvl": UVL})
    accepted, rejected = extract_uvl_files(data)
    assert [name for name, _ in accepted] == ["a.uvl"]
    assert rejected == []


def test_reports_files_that_are_not_uvl():
    accepted, rejected = extract_uvl_files(_zip_bytes({"a.uvl": UVL, "readme.md": b"hi"}))
    assert len(accepted) == 1
    assert _reasons(rejected) == {"readme.md": "Not a .uvl file"}


def test_github_zipball_root_is_stripped_and_folder_filtered():
    data = _zip_bytes({"owner-repo-abc/models/a.uvl": UVL, "owner-repo-abc/other/b.uvl": UVL})
    accepted, rejected = extract_uvl_files(data, folder="models", strip_root=True)
    assert [name for name, _ in accepted] == ["a.uvl"]
    assert rejected == []


# --- invalid ZIPs -----------------------------------------------------------


def test_rejects_data_that_is_not_a_zip():
    with pytest.raises(UVLImportError, match="not a valid ZIP"):
        extract_uvl_files(b"definitely not a zip")


def test_rejects_encrypted_entries():
    archive = bytearray(_zip_bytes({"a.uvl": UVL}))
    central = archive.find(b"PK\x01\x02")
    archive[central + 8] |= 0x1
    accepted, rejected = extract_uvl_files(bytes(archive))
    assert accepted == []
    assert "Encrypted" in _reasons(rejected)["a.uvl"]


# --- malicious ZIPs ---------------------------------------------------------


@pytest.mark.parametrize("name", ["../evil.uvl", "models/../../evil.uvl", "/etc/evil.uvl", "C:/evil.uvl"])
def test_rejects_zip_slip_paths(name):
    accepted, rejected = extract_uvl_files(_zip_bytes({name: UVL}))
    assert accepted == []
    assert "zip slip" in rejected[0]["reason"]


def test_rejects_archives_with_too_many_entries(monkeypatch):
    monkeypatch.setattr(uvl_import, "MAX_ENTRIES", 3)
    data = _zip_bytes({f"m{i}.uvl": UVL for i in range(4)})
    with pytest.raises(UVLImportError, match="too many entries"):
        extract_uvl_files(data)


def test_limits_the_number_of_models(monkeypatch):
    monkeypatch.setattr(uvl_import, "MAX_UVL_FILES", 2)
    accepted, rejected = extract_uvl_files(_zip_bytes({f"m{i}.uvl": UVL for i in range(3)}))
    assert len(accepted) == 2
    assert "Too many models" in rejected[0]["reason"]


def test_rejects_a_model_bigger_than_the_limit(monkeypatch):
    monkeypatch.setattr(uvl_import, "MAX_UVL_BYTES", 10)
    accepted, rejected = extract_uvl_files(_zip_bytes({"big.uvl": b"x" * 11}))
    assert accepted == []
    assert _reasons(rejected) == {"big.uvl": "File too large"}


def test_stops_a_zip_bomb_by_total_uncompressed_size(monkeypatch):
    monkeypatch.setattr(uvl_import, "MAX_TOTAL_UVL_BYTES", 1000)
    # 2 x 600 bytes of zeros compress to almost nothing but expand past the limit
    data = _zip_bytes({"a.uvl": b"\0" * 600, "b.uvl": b"\0" * 600})
    with pytest.raises(UVLImportError, match="zip bomb"):
        extract_uvl_files(data)


def test_rejects_a_compressed_archive_bigger_than_the_limit(monkeypatch):
    monkeypatch.setattr(uvl_import, "MAX_ARCHIVE_BYTES", 10)
    with pytest.raises(UVLImportError, match="too large"):
        extract_uvl_files(_zip_bytes({"a.uvl": UVL}))


# --- GitHub (mocked) --------------------------------------------------------


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://github.com/owner/repo", ("owner", "repo", "", "")),
        ("https://github.com/owner/repo.git", ("owner", "repo", "", "")),
        ("https://github.com/owner/repo/tree/dev", ("owner", "repo", "dev", "")),
        ("https://github.com/owner/repo/tree/main/models/uvl/", ("owner", "repo", "main", "models/uvl")),
    ],
)
def test_parse_github_url(url, expected):
    assert parse_github_url(url) == expected


@pytest.mark.parametrize("url", ["", None, "https://gitlab.com/owner/repo", "http://github.com/owner/repo"])
def test_parse_github_url_rejects_other_urls(url):
    with pytest.raises(UVLImportError, match="public GitHub repository"):
        parse_github_url(url)


def _fake_response(status=200, chunks=(b"zip",)):
    response = MagicMock(status_code=status)
    response.iter_content.return_value = list(chunks)
    return response


def test_download_github_zip_uses_the_zipball_of_the_branch():
    with patch(GET, return_value=_fake_response()) as get:
        data, folder = download_github_zip("https://github.com/owner/repo/tree/main/models")
    assert (data, folder) == (b"zip", "models")
    assert get.call_args.args[0] == "https://api.github.com/repos/owner/repo/zipball/main"


@pytest.mark.parametrize(
    "response, message",
    [
        (_fake_response(status=404), "not found"),
        (_fake_response(status=500), "status 500"),
    ],
)
def test_download_github_zip_reports_http_errors(response, message):
    with patch(GET, return_value=response), pytest.raises(UVLImportError, match=message):
        download_github_zip("https://github.com/owner/repo")


def test_download_github_zip_reports_network_errors():
    with patch(GET, side_effect=requests.ConnectionError()), pytest.raises(UVLImportError, match="reach GitHub"):
        download_github_zip("https://github.com/owner/repo")


def test_download_github_zip_stops_big_repositories(monkeypatch):
    monkeypatch.setattr(uvl_import, "MAX_ARCHIVE_BYTES", 5)
    with patch(GET, return_value=_fake_response(chunks=(b"1234", b"5678"))):
        with pytest.raises(UVLImportError, match="too large"):
            download_github_zip("https://github.com/owner/repo")
