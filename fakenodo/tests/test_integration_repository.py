import os
import tempfile

import pytest

from fakenodo.repository import Deposition, init_db


@pytest.fixture
def test_db():
    fd, path = tempfile.mkstemp()

    os.close(fd)

    old_value = os.environ.get("FAKENODO_DB_PATH")

    os.environ["FAKENODO_DB_PATH"] = path

    init_db()

    yield

    if old_value is None:
        os.environ.pop("FAKENODO_DB_PATH", None)
    else:
        os.environ["FAKENODO_DB_PATH"] = old_value

    os.remove(path)


def test_create_deposition(test_db):
    deposition_id = Deposition.create_deposition({"title": "Test"})

    deposition = Deposition.find_depositon_by_id(deposition_id)

    assert deposition is not None
    assert deposition["id"] == deposition_id
    assert deposition["metadata"]["title"] == "Test"


def test_find_all_depositions(test_db):

    Deposition.create_deposition({"title": "Dataset 1"})

    Deposition.create_deposition({"title": "Dataset 2"})

    depositions = Deposition.find_all_depositions()

    assert len(depositions) == 2


def test_find_non_existing_deposition(test_db):
    deposition = Deposition.find_depositon_by_id(999)

    assert deposition is None


def test_create_deposition_starts_unpublished(test_db):
    deposition_id = Deposition.create_deposition({"title": "Test"})

    deposition = Deposition.find_depositon_by_id(deposition_id)

    assert deposition["published"] == 0
    assert deposition["version"] == 1
    assert deposition["doi"] is None
    assert deposition["concept_doi"] is None


def test_add_file_to_deposition(test_db):

    deposition_id = Deposition.create_deposition({"title": "Test"})

    Deposition.add_file(deposition_id, "model.uvl")

    deposition = Deposition.find_depositon_by_id(deposition_id)

    assert deposition["files"] == ["model.uvl"]


def test_add_multiple_files_to_deposition(test_db):

    deposition_id = Deposition.create_deposition({"title": "Test"})

    Deposition.add_file(deposition_id, "model1.uvl")

    Deposition.add_file(deposition_id, "model2.uvl")

    deposition = Deposition.find_depositon_by_id(deposition_id)

    assert deposition["files"] == ["model1.uvl", "model2.uvl"]


def test_delete_existing_deposition(test_db):
    deposition_id = Deposition.create_deposition({"title": "Test"})

    deleted = Deposition.delete_deposition(deposition_id)

    assert deleted


def test_delete_non_existing_deposition(test_db):
    Deposition.create_deposition({"title": "Test"})

    deleted = Deposition.delete_deposition(10000000)

    assert not deleted


def test_publish_generates_doi(test_db):

    deposition_id = Deposition.create_deposition({"title": "Test"})

    deposition = Deposition.publish_deposition(deposition_id)

    assert 2**51 <= deposition_id < 2**52
    assert deposition["doi"] == f"10.9999/fakenodo.{deposition_id}.1"

    assert deposition["concept_doi"] == f"10.9999/fakenodo.{deposition_id}"

    assert deposition["published"] == 1


def test_new_version_keeps_same_concept_doi(test_db):

    deposition_id = Deposition.create_deposition({"title": "Test"})

    original = Deposition.publish_deposition(deposition_id)

    new_version = Deposition.create_new_version(deposition_id)

    assert new_version["concept_doi"] == original["concept_doi"]

    assert new_version["version"] == 2

    assert new_version["doi"] is None


def test_new_version_generates_new_doi(test_db):

    deposition_id = Deposition.create_deposition({"title": "Test"})

    v1 = Deposition.publish_deposition(deposition_id)

    v2 = Deposition.create_new_version(deposition_id)

    v2 = Deposition.publish_deposition(v2["id"])

    assert v1["doi"] != v2["doi"]


def test_new_versions_from_same_record_get_distinct_dois(test_db):
    deposition_id = Deposition.create_deposition({"title": "Test"})
    Deposition.publish_deposition(deposition_id)
    first = Deposition.create_new_version(deposition_id)
    second = Deposition.create_new_version(deposition_id)
    assert (first["version"], second["version"]) == (2, 3)


def test_new_database_cannot_reuse_the_legacy_id(tmp_path, monkeypatch):
    datasets = []
    for filename in ("before.db", "after.db"):
        monkeypatch.setenv("FAKENODO_DB_PATH", str(tmp_path / filename))
        init_db()
        datasets.append(Deposition.create_deposition({"title": filename}))
    assert datasets[0] != datasets[1]
    assert all(2**51 <= deposition_id < 2**52 for deposition_id in datasets)


def test_new_version_published_keeps_same_concept_doi(test_db):

    deposition_id = Deposition.create_deposition({"title": "Test"})

    v1 = Deposition.publish_deposition(deposition_id)

    v2 = Deposition.create_new_version(deposition_id)

    v2 = Deposition.publish_deposition(v2["id"])

    assert v1["concept_doi"] == v2["concept_doi"]
