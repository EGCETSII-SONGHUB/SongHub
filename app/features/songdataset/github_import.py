"""Import a single song CSV from a public GitHub file URL. Issue #182."""

import os
import re
from urllib.parse import unquote

import requests

from app.features.songdataset import importers
from app.features.songdataset.importers import SongImportError

_BLOB_RE = re.compile(r"^https://github\.com/([\w.-]+)/([\w.-]+)/blob/([^/]+)/(.+\.csv)$", re.IGNORECASE)
_RAW_RE = re.compile(r"^https://raw\.githubusercontent\.com/([\w.-]+)/([\w.-]+)/([^/]+)/(.+\.csv)$", re.IGNORECASE)
TIMEOUT_SECONDS = 10
CHUNK_SIZE = 64 * 1024


def to_raw_url(url: str) -> str:
    """Turn a github.com blob URL or a raw URL into the raw.githubusercontent.com URL."""
    clean = (url or "").strip().split("?")[0].split("#")[0]
    match = _BLOB_RE.match(clean) or _RAW_RE.match(clean)
    if not match:
        raise SongImportError("Use the URL of a public .csv file on GitHub")
    owner, repo, ref, path = match.groups()
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{path}"


def download_csv(url: str) -> tuple[str, bytes]:
    """Download the CSV behind a GitHub URL and return (filename, bytes)."""
    raw_url = to_raw_url(url)
    try:
        response = requests.get(raw_url, timeout=TIMEOUT_SECONDS, stream=True, allow_redirects=False)
    except requests.RequestException as exc:
        raise SongImportError("Could not reach GitHub") from exc
    if response.status_code == 404:
        raise SongImportError("File not found on GitHub (is the repository public?)")
    if response.status_code != 200:
        raise SongImportError(f"GitHub answered with status {response.status_code}")
    data = b""
    for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
        data += chunk
        if len(data) > importers.MAX_IMPORT_BYTES:
            raise SongImportError("The CSV on GitHub is too large")
    return unquote(os.path.basename(raw_url)), data
