from unittest.mock import patch

from fakenodo.service import DepositionService


@patch("fakenodo.service.Deposition.create_deposition")
def test_create_new_deposition(mock_create):

    mock_create.return_value = 123

    result = DepositionService.create_new_deposition(
        {"title": "Test"}
    )

    mock_create.assert_called_once_with(
        {"title": "Test"}
    )

    assert result == {
        "id": 123
    }


@patch("fakenodo.service.Deposition.find_depositon_by_id")
def test_get_deposition_by_id(mock_find):

    mock_find.return_value = {
        "id": 1
    }

    result = DepositionService.get_deposition_by_id(1)

    mock_find.assert_called_once_with(1)

    assert result == {
        "id": 1
    }


@patch("fakenodo.service.Deposition.find_all_depositions")
def test_get_all_depositions(mock_find_all):

    mock_find_all.return_value = [
        {"id": 1},
        {"id": 2}
    ]

    result = DepositionService.get_all_depositions()

    assert len(result) == 2

    mock_find_all.assert_called_once()


@patch("fakenodo.service.Deposition.add_file")
def test_upload_file(mock_add_file):

    mock_add_file.return_value = {
        "id": 1,
        "files": ["model.uvl"]
    }

    result = DepositionService.upload_file(
        1,
        "model.uvl"
    )

    mock_add_file.assert_called_once_with(
        1,
        "model.uvl"
    )

    assert result["files"] == [
        "model.uvl"
    ]


@patch("fakenodo.service.Deposition.delete_deposition")
def test_delete_deposition(mock_delete):
    mock_delete.return_value = True

    result = DepositionService.delete_deposition(1)

    assert result


@patch("fakenodo.service.Deposition.delete_deposition")
def test_delete_non_existing_deposition(mock_delete):
    mock_delete.return_value = False

    result = DepositionService.delete_deposition(1)

    assert not result


@patch("fakenodo.service.Deposition.publish_deposition")
def test_publish_deposition(mock_publish):

    mock_publish.return_value = {
        "id": 1,
        "doi": "10.9999/fakenodo.1.1"
    }

    result = DepositionService.publish_deposition(1)

    mock_publish.assert_called_once_with(1)

    assert result["doi"] == "10.9999/fakenodo.1.1"


@patch("fakenodo.service.Deposition.create_new_version")
def test_create_new_version(mock_new_version):

    mock_new_version.return_value = {
        "id": 2,
        "version": 2
    }

    result = DepositionService.create_new_version(1)

    mock_new_version.assert_called_once_with(1)

    assert result["version"] == 2


@patch("fakenodo.service.Deposition.publish_deposition")
def test_publish_non_existing_deposition(
        mock_publish):

    mock_publish.return_value = None

    result = DepositionService.publish_deposition(999)

    assert result is None


@patch("fakenodo.service.Deposition.create_new_version")
def test_create_new_version_non_existing(
        mock_new_version):

    mock_new_version.return_value = None

    result = DepositionService.create_new_version(
        999
    )

    assert result is None
