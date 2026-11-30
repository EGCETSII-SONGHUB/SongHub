"""Service-level tests for zenodo — orchestration with the HTTP layer mocked.

``ZenodoService`` is a client for the Zenodo REST API. Every test here patches
``app.features.zenodo.services.requests`` so no network call is ever made; the
assertions target the service's own logic: the payloads and URLs it builds, how
it discriminates success from failure status codes, and how it parses responses.
"""

import os
from unittest.mock import MagicMock, patch

import pytest
import requests

from app import db
from app.features.auth.models import User
from app.features.dataset.models import Author, DataSet, DOIMapping, DSMetaData, PublicationType
from app.features.featuremodel.models import FeatureModel, FMMetaData
from app.features.hubfile.models import Hubfile
from app.features.songdataset.models import SongDataset, SongFile, SongMetadata, SongMetrics
from app.features.zenodo.services import ZenodoService

pytestmark = pytest.mark.service


def _response(status_code, payload=None):
    """A stand-in for a ``requests.Response``."""
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = {} if payload is None else payload
    response.content = b""
    return response


def _create_dataset(email, publication_type=PublicationType.NONE, tags=None, authors=None, model_class=DataSet):
    """Persist a minimal DataSet graph the service can read metadata from."""
    user = User(email=email, password="ownerpass")
    db.session.add(user)
    db.session.commit()

    meta_data = DSMetaData(
        title="Sample dataset",
        description="A sample dataset description",
        publication_type=publication_type,
        tags=tags,
    )
    db.session.add(meta_data)
    db.session.commit()

    for author in authors or [Author(name="Jane Doe")]:
        author.ds_meta_data_id = meta_data.id
        db.session.add(author)
    db.session.commit()

    kwargs = {"user_id": user.id, "ds_meta_data_id": meta_data.id}
    if model_class is SongDataset:
        metrics = SongMetrics()
        db.session.add(metrics)
        db.session.flush()
        kwargs["song_metadata"] = SongMetadata(csv_filename="Spotify_Youtube.csv", columns="[]", song_metrics=metrics)
    dataset = model_class(**kwargs)
    db.session.add(dataset)
    db.session.commit()
    return dataset


def _create_feature_model(dataset, uvl_filename):
    fm_meta_data = FMMetaData(
        uvl_filename=uvl_filename,
        title="Sample model",
        description="A sample feature model",
        publication_type=PublicationType.NONE,
    )
    db.session.add(fm_meta_data)
    db.session.commit()

    feature_model = FeatureModel(data_set_id=dataset.id, fm_meta_data_id=fm_meta_data.id)
    db.session.add(feature_model)
    db.session.commit()
    return feature_model


# --------------------------------------------------------------------------
# test_connection / get_all_depositions
# --------------------------------------------------------------------------


def test_test_connection_is_true_on_200_and_targets_the_api_url(test_app):
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.get.return_value = _response(200)
            assert service.test_connection() is True

        requests_mock.get.assert_called_once_with(
            service.ZENODO_API_URL,
            params=service.params,
            headers=service.headers,
        )


def test_test_connection_is_false_on_error_status(test_app):
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.get.return_value = _response(401)
            assert service.test_connection() is False


def test_test_connection_returns_false_on_network_error(test_app):
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.RequestException = requests.RequestException
            requests_mock.get.side_effect = requests.ConnectionError("connection refused")
            assert service.test_connection() is False


def test_get_all_depositions_returns_the_parsed_body(test_app):
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.get.return_value = _response(200, [{"id": 1}, {"id": 2}])
            assert service.get_all_depositions() == [{"id": 1}, {"id": 2}]


def test_get_all_depositions_raises_on_error_status(test_app):
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.get.return_value = _response(500)
            with pytest.raises(Exception, match="Failed to get depositions"):
                service.get_all_depositions()


# --------------------------------------------------------------------------
# create_new_deposition
# --------------------------------------------------------------------------


def test_create_new_deposition_builds_a_dataset_payload(test_app, clean_database):
    with test_app.app_context():
        dataset = _create_dataset("dataset-payload@example.com")
        service = ZenodoService()

        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.return_value = _response(201, {"id": 42})
            assert service.create_new_deposition(dataset) == {"id": 42}

        url, kwargs = requests_mock.post.call_args[0][0], requests_mock.post.call_args[1]
        assert url == service.ZENODO_API_URL
        assert kwargs["params"] == service.params
        assert kwargs["headers"] == service.headers

        metadata = kwargs["json"]["metadata"]
        assert metadata["title"] == "Sample dataset"
        assert metadata["description"] == "A sample dataset description"
        # publication_type "none" means the deposition is a plain dataset, so the key is omitted.
        assert metadata["upload_type"] == "dataset"
        assert "publication_type" not in metadata
        assert metadata["keywords"] == ["uvlhub"]
        assert metadata["access_right"] == "open"
        assert metadata["license"] == "CC-BY-4.0"
        assert metadata["creators"] == [{"name": "Jane Doe"}]


def test_create_new_deposition_builds_a_publication_payload_with_tags_and_authors(test_app, clean_database):
    with test_app.app_context():
        dataset = _create_dataset(
            "publication-payload@example.com",
            publication_type=PublicationType.JOURNAL_ARTICLE,
            tags="spl, uvl",
            authors=[
                Author(name="Jane Doe", affiliation="Uni", orcid="0000-0001"),
                Author(name="John Roe"),
            ],
        )
        service = ZenodoService()

        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.return_value = _response(201, {"id": 7})
            service.create_new_deposition(dataset)

        metadata = requests_mock.post.call_args[1]["json"]["metadata"]
        assert metadata["upload_type"] == "publication"
        assert metadata["publication_type"] == "article"
        assert metadata["keywords"] == ["spl", "uvl", "uvlhub"]
        # affiliation/orcid are only emitted when the author actually has them.
        assert metadata["creators"] == [
            {"name": "Jane Doe", "affiliation": "Uni", "orcid": "0000-0001"},
            {"name": "John Roe"},
        ]


def test_create_new_deposition_raises_when_zenodo_rejects_it(test_app, clean_database):
    with test_app.app_context():
        dataset = _create_dataset("rejected@example.com")
        service = ZenodoService()

        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.return_value = _response(400, {"message": "bad metadata"})
            with pytest.raises(Exception, match="Failed to create deposition"):
                service.create_new_deposition(dataset)


# --------------------------------------------------------------------------
# upload_file
# --------------------------------------------------------------------------


def test_upload_file_posts_the_uvl_file_to_the_deposition(test_app, clean_database, tmp_path, monkeypatch):
    with test_app.app_context():
        dataset = _create_dataset("upload@example.com")
        feature_model = _create_feature_model(dataset, "model.uvl")
        user = db.session.get(User, dataset.user_id)

        file_dir = tmp_path / f"user_{user.id}" / f"dataset_{dataset.id}"
        file_dir.mkdir(parents=True)
        (file_dir / "model.uvl").write_text("features\n    Root\n")

        monkeypatch.setattr("app.features.zenodo.services.uploads_folder_name", lambda: str(tmp_path))
        service = ZenodoService()

        sent = {}

        def _capture_post(url, params=None, data=None, files=None):
            sent["content"] = files["file"].read()
            return _response(201, {"id": 99, "filename": "model.uvl"})

        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.side_effect = _capture_post
            result = service.upload_file(dataset, 42, feature_model, user=user)

        assert result == {"id": 99, "filename": "model.uvl"}
        url, kwargs = requests_mock.post.call_args[0][0], requests_mock.post.call_args[1]
        assert url == f"{service.ZENODO_API_URL}/42/files"
        assert kwargs["params"] == service.params
        assert kwargs["data"] == {"name": "model.uvl"}
        assert sent["content"] == b"features\n    Root\n"
        # The file handle is managed by the service and closed once the upload returns.
        assert kwargs["files"]["file"].closed


def test_upload_file_raises_when_zenodo_rejects_the_upload(test_app, clean_database, tmp_path, monkeypatch):
    with test_app.app_context():
        dataset = _create_dataset("upload-fail@example.com")
        feature_model = _create_feature_model(dataset, "model.uvl")
        user = db.session.get(User, dataset.user_id)

        file_dir = tmp_path / f"user_{user.id}" / f"dataset_{dataset.id}"
        file_dir.mkdir(parents=True)
        (file_dir / "model.uvl").write_text("features\n")

        monkeypatch.setattr("app.features.zenodo.services.uploads_folder_name", lambda: str(tmp_path))
        service = ZenodoService()

        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.return_value = _response(413, {"message": "too large"})
            with pytest.raises(Exception, match="Failed to upload files"):
                service.upload_file(dataset, 42, feature_model, user=user)

        # The file handle is not leaked when the upload is rejected.
        assert requests_mock.post.call_args[1]["files"]["file"].closed


def test_upload_file_supports_song_files(test_app, clean_database, tmp_path, monkeypatch):
    with test_app.app_context():
        dataset = _create_dataset("song-upload@example.com", model_class=SongDataset)
        song_file = SongFile(name="Spotify_Youtube.csv", checksum="checksum", size=4, dataset_id=dataset.id)
        db.session.add(song_file)
        db.session.commit()
        user = db.session.get(User, dataset.user_id)
        file_dir = tmp_path / f"user_{user.id}" / f"dataset_{dataset.id}"
        file_dir.mkdir(parents=True)
        (file_dir / song_file.name).write_bytes(b"Artist,Track\n")
        monkeypatch.setattr("app.features.zenodo.services.uploads_folder_name", lambda: str(tmp_path))

        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.return_value = _response(201, {"id": 7, "filename": song_file.name})
            result = ZenodoService().upload_file(dataset, 7, song_file, user=user)

        assert result["filename"] == song_file.name
        assert requests_mock.post.call_args.kwargs["data"] == {"name": song_file.name}


def test_synchronize_dataset_publishes_song_dataset_without_request_user(
    test_app, clean_database, tmp_path, monkeypatch
):
    with test_app.app_context():
        dataset = _create_dataset("song-sync@example.com", tags="rock, spotify", model_class=SongDataset)
        song_file = SongFile(name="rock.csv", checksum="checksum", size=12, dataset_id=dataset.id)
        db.session.add(song_file)
        db.session.commit()
        file_dir = tmp_path / f"user_{dataset.user_id}" / f"dataset_{dataset.id}"
        file_dir.mkdir(parents=True)
        (file_dir / song_file.name).write_bytes(b"Artist,Track\nGorillaz,Feel Good Inc.\n")
        monkeypatch.setattr("app.features.zenodo.services.uploads_folder_name", lambda: str(tmp_path))

        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.side_effect = [
                _response(201, {"id": 88}),
                _response(201, {"id": 1}),
                _response(202, {"state": "done"}),
            ]
            requests_mock.get.return_value = _response(200, {"id": 88, "doi": "10.5281/zenodo.88"})
            result = ZenodoService().synchronize_dataset(dataset)

        assert result == {"status": "synchronized", "deposition_id": 88, "doi": "10.5281/zenodo.88"}
        assert dataset.ds_meta_data.deposition_id == 88
        assert dataset.ds_meta_data.dataset_doi == "10.5281/zenodo.88"
        create_metadata = requests_mock.post.call_args_list[0].kwargs["json"]["metadata"]
        assert create_metadata["keywords"] == ["rock", "spotify", "songhub"]


def test_synchronize_dataset_publishes_uvl_dataset_without_conceptrecid_or_token(
    test_app, clean_database, tmp_path, monkeypatch
):
    monkeypatch.delenv("ZENODO_ACCESS_TOKEN", raising=False)
    monkeypatch.setenv("ZENODO_API_URL", "http://localhost:5000/fakenodo/api/deposit/depositions")
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    with test_app.app_context():
        dataset = _create_dataset("uvl-sync@example.com", tags="spl")
        fm = _create_feature_model(dataset, "model1.uvl")
        hubfile = Hubfile(name="model1.uvl", checksum="abc", size=15, feature_model_id=fm.id)
        db.session.add(hubfile)
        db.session.commit()

        file_dir = tmp_path / "uploads" / f"user_{dataset.user_id}" / f"dataset_{dataset.id}"
        file_dir.mkdir(parents=True)
        (file_dir / "model1.uvl").write_text("features\n    Root\n")

        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.side_effect = [
                _response(201, {"id": 51}),
                _response(201, {"id": 1}),
                _response(202, {"state": "done"}),
            ]
            requests_mock.get.return_value = _response(200, {"id": 51, "doi": "10.5281/fakenodo.51"})
            result = ZenodoService().synchronize_dataset(dataset)

        assert result == {"status": "synchronized", "deposition_id": 51, "doi": "10.5281/fakenodo.51"}
        assert dataset.ds_meta_data.deposition_id == 51
        assert dataset.ds_meta_data.dataset_doi == "10.5281/fakenodo.51"
        create_metadata = requests_mock.post.call_args_list[0].kwargs["json"]["metadata"]
        assert create_metadata["keywords"] == ["spl", "uvlhub"]


def test_update_deposition_metadata_keeps_existing_doi(test_app, clean_database, monkeypatch):
    monkeypatch.setenv("ZENODO_API_URL", "http://fakenodo.test/api/deposit/depositions")
    with test_app.app_context():
        dataset = _create_dataset("meta-edit@example.com", model_class=SongDataset)
        dataset.ds_meta_data.deposition_id = 12
        dataset.ds_meta_data.dataset_doi = "10.5281/fakenodo.12"
        db.session.commit()

        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.put.return_value = _response(200, {"id": 12, "doi": "10.5281/fakenodo.12"})
            result = ZenodoService().update_deposition_metadata(dataset)

        assert result == {"status": "synchronized", "deposition_id": 12, "doi": "10.5281/fakenodo.12"}
        assert dataset.ds_meta_data.dataset_doi == "10.5281/fakenodo.12"
        requests_mock.put.assert_called_once()
        assert requests_mock.put.call_args[0][0] == "http://fakenodo.test/api/deposit/depositions/12"


def test_create_new_version_mints_new_doi_and_records_doi_mapping(test_app, clean_database, tmp_path, monkeypatch):
    monkeypatch.setenv("ZENODO_API_URL", "http://fakenodo.test/api/deposit/depositions")
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    with test_app.app_context():
        dataset = _create_dataset("newver@example.com", model_class=SongDataset)
        dataset.ds_meta_data.deposition_id = 12
        dataset.ds_meta_data.dataset_doi = "10.5281/fakenodo.12"
        song_file = SongFile(name="v2.csv", checksum="def", size=14, dataset_id=dataset.id)
        db.session.add(song_file)
        db.session.commit()

        file_dir = tmp_path / "uploads" / f"user_{dataset.user_id}" / f"dataset_{dataset.id}"
        file_dir.mkdir(parents=True)
        (file_dir / "v2.csv").write_bytes(b"Artist,Track\n")

        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.side_effect = [
                _response(
                    201,
                    {
                        "id": 12,
                        "links": {"latest_draft": "http://fakenodo.test/api/deposit/depositions/13"},
                    },
                ),
                _response(201, {"id": 2}),
                _response(202, {"state": "done"}),
            ]
            requests_mock.put.return_value = _response(200, {"id": 13})
            requests_mock.get.return_value = _response(200, {"id": 13, "doi": "10.5281/fakenodo.13"})
            result = ZenodoService().create_new_version(dataset)

        assert result == {
            "status": "synchronized",
            "deposition_id": 13,
            "doi": "10.5281/fakenodo.13",
            "previous_doi": "10.5281/fakenodo.12",
        }
        assert dataset.ds_meta_data.deposition_id == 13
        assert dataset.ds_meta_data.dataset_doi == "10.5281/fakenodo.13"
        mapping = DOIMapping.query.filter_by(dataset_doi_old="10.5281/fakenodo.12").first()
        assert mapping is not None
        assert mapping.dataset_doi_new == "10.5281/fakenodo.13"


def test_fakenodo_202_newversion_and_405_put_are_supported(test_app, clean_database, tmp_path, monkeypatch):
    monkeypatch.setenv("ZENODO_API_URL", "http://fakenodo:5000/api/deposit/depositions")
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    with test_app.app_context():
        dataset = _create_dataset("fakenodo202@example.com", model_class=SongDataset)
        dataset.ds_meta_data.deposition_id = 12
        dataset.ds_meta_data.dataset_doi = "10.9999/fakenodo.12.1"
        song_file = SongFile(name="v2.csv", checksum="def", size=14, dataset_id=dataset.id)
        db.session.add(song_file)
        db.session.commit()

        file_dir = tmp_path / "uploads" / f"user_{dataset.user_id}" / f"dataset_{dataset.id}"
        file_dir.mkdir(parents=True)
        (file_dir / "v2.csv").write_bytes(b"Artist,Track\n")

        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.put.return_value = _response(405)
            meta_result = service.update_deposition_metadata(dataset)
        assert meta_result == {
            "status": "synchronized",
            "deposition_id": 12,
            "doi": "10.9999/fakenodo.12.1",
        }

        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.side_effect = [
                _response(
                    202,
                    {"id": 13, "concept_doi": "10.9999/fakenodo.12", "version": 2, "doi": None},
                ),
                _response(201, {"filename": "v2.csv"}),
                _response(202, {"id": 13, "doi": "10.9999/fakenodo.12.2"}),
            ]
            requests_mock.put.return_value = _response(405)
            requests_mock.get.return_value = _response(200, {"id": 13, "doi": "10.9999/fakenodo.12.2"})
            ver_result = service.create_new_version(dataset)

        assert ver_result["deposition_id"] == 13
        assert ver_result["doi"] == "10.9999/fakenodo.12.2"
        mapping = DOIMapping.query.filter_by(dataset_doi_old="10.9999/fakenodo.12.1").first()
        assert mapping is not None
        assert mapping.dataset_doi_new == "10.9999/fakenodo.12.2"


# --------------------------------------------------------------------------
# publish_deposition / get_deposition / get_doi
# --------------------------------------------------------------------------


def test_publish_deposition_calls_the_publish_action(test_app):
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.return_value = _response(202, {"state": "done"})
            assert service.publish_deposition(11) == {"state": "done"}

        requests_mock.post.assert_called_once_with(
            f"{service.ZENODO_API_URL}/11/actions/publish",
            params=service.params,
            headers=service.headers,
        )


def test_publish_deposition_raises_on_unexpected_status(test_app):
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            # 201 is a success code elsewhere but publishing must answer 202.
            requests_mock.post.return_value = _response(201)
            with pytest.raises(Exception, match="Failed to publish deposition"):
                service.publish_deposition(11)


def test_get_deposition_requests_the_deposition_url(test_app):
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.get.return_value = _response(200, {"id": 11, "doi": "10.5281/zenodo.11"})
            assert service.get_deposition(11) == {"id": 11, "doi": "10.5281/zenodo.11"}

        requests_mock.get.assert_called_once_with(
            f"{service.ZENODO_API_URL}/11",
            params=service.params,
            headers=service.headers,
        )


def test_get_deposition_raises_on_error_status(test_app):
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.get.return_value = _response(404)
            with pytest.raises(Exception, match="Failed to get deposition"):
                service.get_deposition(11)


def test_get_doi_extracts_the_doi_from_the_deposition(test_app):
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.get.return_value = _response(200, {"id": 11, "doi": "10.5281/zenodo.11"})
            assert service.get_doi(11) == "10.5281/zenodo.11"


def test_get_doi_is_none_when_the_deposition_has_no_doi(test_app):
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.get.return_value = _response(200, {"id": 11})
            assert service.get_doi(11) is None


# --------------------------------------------------------------------------
# test_full_connection
# --------------------------------------------------------------------------


def test_full_connection_creates_uploads_and_deletes_the_deposition(test_app, tmp_path, monkeypatch):
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.side_effect = [_response(201, {"id": 55}), _response(201, {"id": 1})]
            requests_mock.delete.return_value = _response(204)
            response = service.test_full_connection()

        assert response.get_json() == {"success": True, "messages": []}

        create_call, upload_call = requests_mock.post.call_args_list
        assert create_call[0][0] == service.ZENODO_API_URL
        assert create_call[1]["json"]["metadata"]["title"] == "Test Deposition"
        assert create_call[1]["json"]["metadata"]["upload_type"] == "dataset"
        assert upload_call[0][0] == f"{service.ZENODO_API_URL}/55/files"
        assert upload_call[1]["data"] == {"name": "test_file.txt"}
        requests_mock.delete.assert_called_once_with(
            f"{service.ZENODO_API_URL}/55",
            params=service.params,
        )
        # The temporary probe file is cleaned up on the happy path.
        assert not os.path.exists(str(tmp_path / "test_file.txt"))


def test_full_connection_reports_failure_when_the_deposition_cannot_be_created(test_app, tmp_path, monkeypatch):
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.return_value = _response(403)
            response = service.test_full_connection()

        body = response.get_json()
        assert body["success"] is False
        assert any("403" in message for message in body["messages"])
        # Nothing was created, so nothing may be uploaded or deleted.
        assert requests_mock.post.call_count == 1
        requests_mock.delete.assert_not_called()
        # The temporary probe file is cleaned up even when creation fails.
        assert not os.path.exists(str(tmp_path / "test_file.txt"))


def test_full_connection_reports_a_failed_upload_but_still_deletes_the_deposition(test_app, tmp_path, monkeypatch):
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.side_effect = [_response(201, {"id": 66}), _response(400)]
            requests_mock.delete.return_value = _response(204)
            response = service.test_full_connection()

        body = response.get_json()
        assert body["success"] is False
        assert any("400" in message for message in body["messages"])
        requests_mock.delete.assert_called_once_with(
            f"{service.ZENODO_API_URL}/66",
            params=service.params,
        )


def test_full_connection_reports_a_failed_cleanup_delete(test_app, tmp_path, monkeypatch):
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    with test_app.app_context():
        service = ZenodoService()
        with patch("app.features.zenodo.services.requests") as requests_mock:
            requests_mock.post.side_effect = [_response(201, {"id": 77}), _response(201, {"id": 1})]
            requests_mock.delete.return_value = _response(500)
            response = service.test_full_connection()

        body = response.get_json()
        # A failed delete leaves an orphan deposition behind, so it is a failure.
        assert body["success"] is False
        assert any("delete" in message and "500" in message for message in body["messages"])
        assert not os.path.exists(str(tmp_path / "test_file.txt"))
