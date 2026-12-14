from unittest.mock import MagicMock, patch

import pytest
import requests

from app.features.songdataset import importers
from app.features.songdataset.github_import import download_csv, to_raw_url
from app.features.songdataset.importers import SongImportError

pytestmark = pytest.mark.unit

RAW = "https://raw.githubusercontent.com/owner/repo/main/data/songs.csv"
GET = "app.features.songdataset.github_import.requests.get"


def _fake_response(status=200, chunks=(b"Artist,Track\n",)):
    response = MagicMock(status_code=status)
    response.iter_content.return_value = list(chunks)
    return response


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/owner/repo/blob/main/data/songs.csv",
        "https://github.com/owner/repo/blob/main/data/songs.csv?raw=true",
        "  https://github.com/owner/repo/blob/main/data/songs.csv#L1  ",
        RAW,
    ],
)
def test_to_raw_url_accepts_github_file_urls(url):
    assert to_raw_url(url) == RAW


@pytest.mark.parametrize(
    "url",
    [
        "",
        None,
        "https://evil.com/owner/repo/blob/main/songs.csv",
        "http://github.com/owner/repo/blob/main/songs.csv",
        "https://github.com/owner/repo/blob/main/notes.txt",
        "https://github.com/owner/repo",
    ],
)
def test_to_raw_url_rejects_other_urls(url):
    with pytest.raises(SongImportError):
        to_raw_url(url)


@patch(GET)
def test_download_csv_returns_name_and_bytes(get_mock):
    get_mock.return_value = _fake_response(chunks=(b"Artist,", b"Track\n"))

    name, data = download_csv("https://github.com/owner/repo/blob/main/data/songs.csv")

    assert name == "songs.csv"
    assert data == b"Artist,Track\n"
    assert get_mock.call_args.args[0] == RAW
    assert get_mock.call_args.kwargs["allow_redirects"] is False


@patch(GET)
def test_download_csv_decodes_spaces_in_filename(get_mock):
    get_mock.return_value = _fake_response()

    name, _ = download_csv("https://github.com/owner/repo/blob/main/my%20songs.csv")

    assert name == "my songs.csv"


@pytest.mark.parametrize("status, text", [(404, "not found"), (500, "status 500")])
@patch(GET)
def test_download_csv_reports_github_errors(get_mock, status, text):
    get_mock.return_value = _fake_response(status=status)

    with pytest.raises(SongImportError, match=text):
        download_csv(RAW)


@patch(GET, side_effect=requests.Timeout)
def test_download_csv_reports_network_errors(get_mock):
    with pytest.raises(SongImportError, match="Could not reach GitHub"):
        download_csv(RAW)


@patch(GET)
def test_download_csv_rejects_too_large_files(get_mock, monkeypatch):
    monkeypatch.setattr(importers, "MAX_IMPORT_BYTES", 10)
    get_mock.return_value = _fake_response(chunks=(b"123456", b"789012"))

    with pytest.raises(SongImportError, match="too large"):
        download_csv(RAW)
