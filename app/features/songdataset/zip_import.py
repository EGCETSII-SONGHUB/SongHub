import os
import zipfile

from app.features.songdataset.importers import MAX_IMPORT_BYTES, SongImportError


def _is_candidate(info: zipfile.ZipInfo) -> bool:
    name = info.filename
    base = os.path.basename(name)
    return (
        not info.is_dir()
        and base.lower().endswith(".csv")
        and not base.startswith(".")
        and not name.startswith("__MACOSX/")
    )


def extract_single_csv(file_storage) -> tuple[str, bytes]:
    """Return (filename, bytes) of the only CSV inside an uploaded ZIP."""
    if not file_storage or not (file_storage.filename or "").lower().endswith(".zip"):
        raise SongImportError("Please upload a .zip file")
    try:
        with zipfile.ZipFile(file_storage.stream) as archive:
            candidates = [info for info in archive.infolist() if _is_candidate(info)]
            if not candidates:
                raise SongImportError("The ZIP does not contain any CSV file")
            if len(candidates) > 1:
                raise SongImportError("The ZIP must contain exactly one CSV file")
            info = candidates[0]
            if info.flag_bits & 0x1:
                raise SongImportError("Encrypted ZIP files are not supported")
            if info.file_size > MAX_IMPORT_BYTES:
                raise SongImportError("The CSV inside the ZIP is too large")
            with archive.open(info) as stream:
                data = stream.read(MAX_IMPORT_BYTES + 1)
    except zipfile.BadZipFile as exc:
        raise SongImportError("The file is not a valid ZIP archive") from exc
    if len(data) > MAX_IMPORT_BYTES:
        raise SongImportError("The CSV inside the ZIP is too large")
    return os.path.basename(info.filename), data
