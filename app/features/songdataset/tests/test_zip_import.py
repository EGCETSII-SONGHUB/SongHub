import io
from zipfile import ZipFile

import pytest
from werkzeug.datastructures import FileStorage

from app.features.songdataset import zip_import
from app.features.songdataset.importers import SongImportError
from app.features.songdataset.zip_import import extract_single_csv

pytestmark = pytest.mark.unit

CSV = b"Artist,Track\nA,B\n"


def _zip_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def _upload(data: bytes, filename: str = "songs.zip") -> FileStorage:
    return FileStorage(stream=io.BytesIO(data), filename=filename)


def test_extracts_csv_inside_folder():
    name, data = extract_single_csv(_upload(_zip_bytes({"data/songs.csv": CSV})))
    assert name == "songs.csv"
    assert data == CSV


def test_accepts_uppercase_extensions():
    name, _ = extract_single_csv(_upload(_zip_bytes({"SONGS.CSV": CSV}), filename="SONGS.ZIP"))
    assert name == "SONGS.CSV"


def test_ignores_macos_metadata_and_hidden_files():
    archive = _zip_bytes({"songs.csv": CSV, "__MACOSX/._songs.csv": b"junk", ".hidden.csv": b"junk"})
    name, data = extract_single_csv(_upload(archive))
    assert name == "songs.csv"
    assert data == CSV


def test_strips_path_traversal_from_name():
    name, _ = extract_single_csv(_upload(_zip_bytes({"../../evil.csv": CSV})))
    assert name == "evil.csv"


@pytest.mark.parametrize(
    "upload, message",
    [
        (None, "Please upload a .zip file"),
        (_upload(b"whatever", filename="songs.rar"), "Please upload a .zip file"),
        (_upload(b"not a zip at all"), "not a valid ZIP"),
        (_upload(_zip_bytes({"readme.txt": b"hi"})), "does not contain any CSV"),
        (_upload(_zip_bytes({"a.csv": CSV, "b/c.csv": CSV})), "exactly one CSV"),
    ],
)
def test_rejects_invalid_uploads(upload, message):
    with pytest.raises(SongImportError, match=message):
        extract_single_csv(upload)


def test_rejects_encrypted_csv():
    archive = bytearray(_zip_bytes({"songs.csv": CSV}))
    central = archive.find(b"PK\x01\x02")
    archive[central + 8] |= 0x1
    with pytest.raises(SongImportError, match="Encrypted"):
        extract_single_csv(_upload(bytes(archive)))


def test_rejects_csv_over_size_limit(monkeypatch):
    monkeypatch.setattr(zip_import, "MAX_IMPORT_BYTES", 10)
    with pytest.raises(SongImportError, match="too large"):
        extract_single_csv(_upload(_zip_bytes({"songs.csv": CSV})))
