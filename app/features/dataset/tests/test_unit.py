"""Unit tests for dataset — pure logic, no app context and no database.

The helpers under test are either module-level functions or methods that only
read attributes off ``self``, so they are exercised against lightweight stubs
instead of persisted rows.
"""

import hashlib
import os
import tempfile
from types import SimpleNamespace

import pytest

from app.features.dataset import storage
from app.features.dataset.forms import DataSetForm
from app.features.dataset.models import DataSet, PublicationType
from app.features.dataset.services import DataSetService, SizeService, calculate_checksum_and_size

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "size, expected",
    [
        (0, "0 bytes"),
        (512, "512 bytes"),
        (1023, "1023 bytes"),
        (1024, "1.0 KB"),
        (1536, "1.5 KB"),
        (1024**2, "1.0 MB"),
        (5 * 1024**2, "5.0 MB"),
        (1024**3, "1.0 GB"),
    ],
)
def test_get_human_readable_size_picks_the_right_unit(size, expected):
    assert SizeService().get_human_readable_size(size) == expected


def test_calculate_checksum_and_size_matches_file_contents(tmp_path):
    content = b"features\n\tRoot\n"
    uvl = tmp_path / "model.uvl"
    uvl.write_bytes(content)

    checksum, size = calculate_checksum_and_size(str(uvl))

    assert checksum == hashlib.md5(content).hexdigest()
    assert size == len(content)


def test_convert_publication_type_maps_enum_value_to_name():
    assert DataSetForm.convert_publication_type(None, "article") == "JOURNAL_ARTICLE"
    assert DataSetForm.convert_publication_type(None, "datamanagementplan") == "DATA_MANAGEMENT_PLAN"


def test_convert_publication_type_falls_back_to_none_for_unknown_values():
    assert DataSetForm.convert_publication_type(None, "not-a-publication-type") == "NONE"


def test_get_cleaned_publication_type_humanises_the_enum_name():
    dataset = SimpleNamespace(ds_meta_data=SimpleNamespace(publication_type=PublicationType.DATA_MANAGEMENT_PLAN))

    assert DataSet.get_cleaned_publication_type(dataset) == "Data Management Plan"


def test_get_zenodo_url_is_none_without_a_dataset_doi():
    dataset = SimpleNamespace(ds_meta_data=SimpleNamespace(deposition_id=42, dataset_doi=None))

    assert DataSet.get_zenodo_url(dataset) is None


@pytest.mark.parametrize(
    "domain, environment, origin",
    [
        ("https://songhub-gbmi.onrender.com/", "production", "https://songhub-gbmi.onrender.com"),
        ("songhub-gbmi.onrender.com", "production", "https://songhub-gbmi.onrender.com"),
        ("localhost:5000", "development", "http://localhost:5000"),
    ],
)
def test_get_uvlhub_doi_uses_one_scheme(monkeypatch, domain, environment, origin):
    monkeypatch.setenv("DOMAIN", domain)
    monkeypatch.setenv("FLASK_ENV", environment)
    dataset = SimpleNamespace(ds_meta_data=SimpleNamespace(dataset_doi="10.9999/fakenodo.1.1"))
    assert DataSetService.get_uvlhub_doi(None, dataset) == f"{origin}/doi/10.9999/fakenodo.1.1"


def test_get_zenodo_url_is_none_without_a_deposition_id():
    dataset = SimpleNamespace(ds_meta_data=SimpleNamespace(deposition_id=None, dataset_doi="10.1234/dataset1"))

    assert DataSet.get_zenodo_url(dataset) is None


def test_get_zenodo_url_points_at_the_deposition_record(monkeypatch):
    monkeypatch.delenv("ZENODO_API_URL", raising=False)
    dataset = SimpleNamespace(ds_meta_data=SimpleNamespace(deposition_id=42, dataset_doi="10.1234/dataset1"))

    assert DataSet.get_zenodo_url(dataset) == "https://zenodo.org/record/42"


def test_get_zenodo_url_points_at_the_sandbox_record(monkeypatch):
    monkeypatch.setenv("ZENODO_API_URL", "https://sandbox.zenodo.org/records")
    dataset = SimpleNamespace(ds_meta_data=SimpleNamespace(deposition_id=42, dataset_doi="10.1234/dataset1"))

    assert DataSet.get_zenodo_url(dataset) == "https://sandbox.zenodo.org/records/42"


def test_get_zenodo_url_and_record_url_use_fakenodo_when_configured(monkeypatch):
    monkeypatch.setenv("ZENODO_API_URL", "http://localhost:5001/api/deposit/depositions/")
    dataset = SimpleNamespace(ds_meta_data=SimpleNamespace(deposition_id=42, dataset_doi="10.9999/fakenodo.42.1"))

    expected = "http://localhost:5001/api/deposit/depositions/42"
    assert DataSet.get_zenodo_url(dataset) == expected
    assert DataSet.get_zenodo_record_url(dataset) == expected

    monkeypatch.setenv("ZENODO_API_URL", "http://fakenodo:5000/api/deposit/depositions")
    assert DataSet.get_zenodo_url(dataset) == expected
    assert DataSet.get_zenodo_record_url(dataset) == expected


def test_get_zenodo_record_url_defaults_by_flask_env(monkeypatch):
    monkeypatch.delenv("ZENODO_API_URL", raising=False)
    dataset = SimpleNamespace(ds_meta_data=SimpleNamespace(deposition_id=7, dataset_doi="10.1234/d7"))

    monkeypatch.setenv("FLASK_ENV", "development")
    assert DataSet.get_zenodo_record_url(dataset) == "https://sandbox.zenodo.org/records/7"

    monkeypatch.setenv("FLASK_ENV", "production")
    assert DataSet.get_zenodo_record_url(dataset) == "https://zenodo.org/records/7"


def test_files_and_sizes_are_aggregated_across_feature_models():
    dataset = SimpleNamespace(
        feature_models=[
            SimpleNamespace(files=[SimpleNamespace(size=100), SimpleNamespace(size=200)]),
            SimpleNamespace(files=[SimpleNamespace(size=724)]),
        ]
    )

    assert DataSet.get_files_count(dataset) == 3
    assert DataSet.get_file_total_size(dataset) == 1024
    assert len(DataSet.files(dataset)) == 3


def test_publication_type_none_is_the_documented_default_value():
    assert PublicationType.NONE.value == "none"
    assert PublicationType("article") is PublicationType.JOURNAL_ARTICLE


def test_resolve_uploads_root_uses_working_dir_when_writable(monkeypatch, tmp_path):
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    monkeypatch.delenv("UPLOADS_DIR", raising=False)

    assert storage.resolve_uploads_root() == str(tmp_path / "uploads")
    assert storage.dataset_directory(7, 15) == os.path.join(str(tmp_path / "uploads"), "user_7", "dataset_15")


def test_resolve_uploads_root_falls_back_when_working_dir_is_unwritable(monkeypatch):
    monkeypatch.setenv("WORKING_DIR", "/workspace/")
    monkeypatch.delenv("UPLOADS_DIR", raising=False)
    monkeypatch.setattr(storage, "_can_create_or_write", lambda path: path == "uploads")

    assert storage.resolve_uploads_root() == "uploads"
    assert storage.dataset_directory(3, 9) == os.path.join("uploads", "user_3", "dataset_9")


def test_resolve_uploads_root_and_temp_dir_fall_back_to_tempdir_when_cwd_unwritable(monkeypatch):
    monkeypatch.setenv("WORKING_DIR", "/workspace/")
    monkeypatch.delenv("UPLOADS_DIR", raising=False)
    monkeypatch.setattr(storage, "_can_create_or_write", lambda _path: False)

    expected_root = os.path.join(tempfile.gettempdir(), "songhub_uploads")
    assert storage.resolve_uploads_root() == expected_root
    assert storage.dataset_directory(4, 11) == os.path.join(expected_root, "user_4", "dataset_11")
    assert storage.user_temp_directory(4) == os.path.join(expected_root, "temp", "4")
