"""Import several UVL models at once from a ZIP file or a public GitHub repository. Issue #182.

Both sources end up as a ZIP archive in memory, so the same safety checks apply:
- zip slip: entries with absolute paths or ``..`` are rejected and nothing is ever
  extracted to disk with the name stored in the archive;
- zip bombs: limits on the number of entries, on the size of each model and on the
  total uncompressed size, checked on the bytes actually read (not only the header).
"""

import io
import posixpath
import re
import zipfile

import requests

MAX_ARCHIVE_BYTES = 50 * 1024 * 1024  # compressed ZIP / GitHub download
MAX_ENTRIES = 1000  # entries (files + folders) inside the ZIP
MAX_UVL_FILES = 100  # models imported in one go
MAX_UVL_BYTES = 10 * 1024 * 1024  # per model, same as the Dropzone (10 MB)
MAX_TOTAL_UVL_BYTES = 50 * 1024 * 1024  # all models together, uncompressed

TIMEOUT_SECONDS = 15
CHUNK_SIZE = 64 * 1024
_REPO_RE = re.compile(
    r"^https://github\.com/(?P<owner>[\w.-]+)/(?P<repo>[\w.-]+?)(?:\.git)?"
    r"(?:/tree/(?P<ref>[^/]+)(?:/(?P<folder>.+?))?)?/?$",
    re.IGNORECASE,
)


class UVLImportError(ValueError):
    """The whole import failed (bad archive, bad URL, limits exceeded...)."""


def _unsafe_name(name: str) -> bool:
    normalized = name.replace("\\", "/")
    return normalized.startswith("/") or bool(re.match(r"^[A-Za-z]:", normalized)) or ".." in normalized.split("/")


def _is_ignored(name: str) -> bool:
    base = posixpath.basename(name)
    return name.startswith("__MACOSX/") or base.startswith(".")


def extract_uvl_files(data: bytes, folder: str = "", strip_root: bool = False):
    """Return ``(accepted, rejected)`` from the ZIP bytes.

    ``accepted`` is a list of ``(filename, bytes)``; ``rejected`` a list of
    ``{"file": name, "reason": text}``. Flamapy validation happens later, when
    each file is stored (``UVLDatasetService.save_temp_uvl_bytes``).
    """
    if len(data) > MAX_ARCHIVE_BYTES:
        raise UVLImportError("The ZIP file is too large")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise UVLImportError("The file is not a valid ZIP archive") from exc

    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_ENTRIES:
            raise UVLImportError(f"The ZIP has too many entries (max {MAX_ENTRIES})")

        folder = folder.strip("/")
        accepted, rejected, total = [], [], 0
        for info in infos:
            name = info.filename
            if strip_root:  # GitHub zipballs wrap everything in "<owner>-<repo>-<sha>/"
                name = name.split("/", 1)[1] if "/" in name else ""
            if not name or info.is_dir() or _is_ignored(name):
                continue
            if folder and not name.startswith(folder + "/"):
                continue
            if _unsafe_name(name):
                rejected.append({"file": name, "reason": "Unsafe path inside the ZIP (zip slip)"})
                continue
            if not name.lower().endswith(".uvl"):
                rejected.append({"file": name, "reason": "Not a .uvl file"})
                continue
            if len(accepted) >= MAX_UVL_FILES:
                rejected.append({"file": name, "reason": f"Too many models (max {MAX_UVL_FILES})"})
                continue
            if info.flag_bits & 0x1:
                rejected.append({"file": name, "reason": "Encrypted files are not supported"})
                continue
            if info.file_size > MAX_UVL_BYTES:
                rejected.append({"file": name, "reason": "File too large"})
                continue
            with archive.open(info) as stream:
                content = stream.read(MAX_UVL_BYTES + 1)  # never trust the header size
            if len(content) > MAX_UVL_BYTES:
                rejected.append({"file": name, "reason": "File too large"})
                continue
            total += len(content)
            if total > MAX_TOTAL_UVL_BYTES:
                raise UVLImportError("The ZIP is too large once uncompressed (possible zip bomb)")
            accepted.append((posixpath.basename(name), content))
    return accepted, rejected


def parse_github_url(url: str) -> tuple[str, str, str, str]:
    """Return ``(owner, repo, ref, folder)`` from a public GitHub repository URL."""
    clean = (url or "").strip().split("?")[0].split("#")[0]
    match = _REPO_RE.match(clean)
    if not match:
        raise UVLImportError("Use the URL of a public GitHub repository, e.g. https://github.com/owner/repo")
    return match["owner"], match["repo"], match["ref"] or "", match["folder"] or ""


def download_github_zip(url: str) -> tuple[bytes, str]:
    """Download the repository (optionally a branch) as ZIP; return ``(bytes, folder)``."""
    owner, repo, ref, folder = parse_github_url(url)
    zip_url = f"https://api.github.com/repos/{owner}/{repo}/zipball/{ref}".rstrip("/")
    try:
        response = requests.get(zip_url, timeout=TIMEOUT_SECONDS, stream=True)
    except requests.RequestException as exc:
        raise UVLImportError("Could not reach GitHub") from exc
    if response.status_code == 404:
        raise UVLImportError("Repository or branch not found on GitHub (is it public?)")
    if response.status_code != 200:
        raise UVLImportError(f"GitHub answered with status {response.status_code}")
    data = b""
    for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
        data += chunk
        if len(data) > MAX_ARCHIVE_BYTES:
            raise UVLImportError("The repository is too large to import")
    return data, folder


def import_uvl_files(files, current_user) -> dict:
    """Validate with flamapy and store each model; build the JSON for the route."""
    from app.features.featuremodel.uvl_dataset_service import UVLDatasetService

    accepted, rejected = files
    service = UVLDatasetService()
    imported = []
    for name, content in accepted:
        result = service.save_temp_uvl_bytes(name, content, current_user)
        if result["status"] == "ok":
            imported.append(result["filename"])
        else:
            rejected.append({"file": name, "reason": result["message"]})
    code = 200 if imported else 400
    message = f"{len(imported)} model(s) imported, {len(rejected)} rejected"
    if not imported and not rejected:
        message = "No .uvl files were found"
    return {"code": code, "message": message, "imported": imported, "rejected": rejected}


def import_from_zip(file_storage, current_user) -> dict:
    if not file_storage or not (file_storage.filename or "").lower().endswith(".zip"):
        raise UVLImportError("Please upload a .zip file")
    data = file_storage.stream.read(MAX_ARCHIVE_BYTES + 1)
    return import_uvl_files(extract_uvl_files(data), current_user)


def import_from_github(url: str, current_user) -> dict:
    data, folder = download_github_zip(url)
    return import_uvl_files(extract_uvl_files(data, folder=folder, strip_root=True), current_user)
