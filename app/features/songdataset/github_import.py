"""Import a single song CSV from a public GitHub file URL. Issue #182."""

import re

from app.features.songdataset.importers import SongImportError

_BLOB_RE = re.compile(r"^https://github\.com/([\w.-]+)/([\w.-]+)/blob/([^/]+)/(.+\.csv)$", re.IGNORECASE)
_RAW_RE = re.compile(r"^https://raw\.githubusercontent\.com/([\w.-]+)/([\w.-]+)/([^/]+)/(.+\.csv)$", re.IGNORECASE)


def to_raw_url(url: str) -> str:
    """Turn a github.com blob URL or a raw URL into the raw.githubusercontent.com URL."""
    clean = (url or "").strip().split("?")[0].split("#")[0]
    match = _BLOB_RE.match(clean) or _RAW_RE.match(clean)
    if not match:
        raise SongImportError("Use the URL of a public .csv file on GitHub")
    owner, repo, ref, path = match.groups()
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{path}"
