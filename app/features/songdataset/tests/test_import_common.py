from types import SimpleNamespace

import pytest

from app.features.songdataset.services import SongDatasetService
from app.features.songdataset.validation import EXPECTED_COLUMNS

pytestmark = pytest.mark.service

VALID_HEADER = ",".join(EXPECTED_COLUMNS)
VALID_ROW = (
    "spotify,youtube,Gorillaz,Feel Good Inc.,Demon Days,album,0.8,0.7,6,-6.5,0.1,0.01,0.002,0.6,0.7,138,222640,"
    "10000,20000,500,20,True,True,Gorillaz,Feel Good Inc.,Official video"
)


def _csv_bytes():
    return (VALID_HEADER + "\n" + VALID_ROW + "\n").encode("utf-8")


@pytest.fixture
def fake_user(tmp_path):
    temp_dir = tmp_path / "temp"
    return SimpleNamespace(temp_folder=lambda: str(temp_dir)), temp_dir


def test_save_temp_csv_bytes_stores_valid_csv(fake_user):
    user, temp_dir = fake_user
    result = SongDatasetService().save_temp_csv_bytes("songs.csv", _csv_bytes(), user)

    assert result["code"] == 200
    assert result["filename"] == "songs.csv"
    assert result["rows"] == 1
    assert result["summary"]["number_of_artists"] == 1
    assert (temp_dir / "songs.csv").exists()


def test_save_temp_csv_bytes_rejects_and_removes_invalid_csv(fake_user):
    user, temp_dir = fake_user
    result = SongDatasetService().save_temp_csv_bytes("bad.csv", b"Artist,Track\nGorillaz,Feel Good Inc.\n", user)

    assert result["code"] == 400
    assert "Missing required columns" in result["message"]
    assert not (temp_dir / "bad.csv").exists()


@pytest.mark.parametrize("filename", ["notes.txt", "", None, "folder/"])
def test_save_temp_csv_bytes_rejects_non_csv_names(fake_user, filename):
    user, _ = fake_user
    result = SongDatasetService().save_temp_csv_bytes(filename, _csv_bytes(), user)

    assert result["code"] == 400


def test_save_temp_csv_bytes_strips_path_from_filename(fake_user):
    user, temp_dir = fake_user
    result = SongDatasetService().save_temp_csv_bytes("../../evil.csv", _csv_bytes(), user)

    assert result["code"] == 200
    assert result["filename"] == "evil.csv"
    assert (temp_dir / "evil.csv").exists()
