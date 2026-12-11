import logging
import os
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv
from flask import Response, jsonify
from flask_login import current_user
from splent_framework.configuration.configuration import uploads_folder_name
from splent_framework.services.BaseService import BaseService

from app.features.dataset.models import DataSet, DOIMapping
from app.features.dataset.storage import dataset_directory, resolve_writable_dir
from app.features.zenodo.repositories import ZenodoRepository

logger = logging.getLogger(__name__)

load_dotenv()


class ZenodoService(BaseService):

    def get_zenodo_url(self):

        FLASK_ENV = os.getenv("FLASK_ENV", "development")

        if FLASK_ENV == "production":
            default_url = "https://zenodo.org/api/deposit/depositions"
        else:
            default_url = "https://sandbox.zenodo.org/api/deposit/depositions"

        url = (os.getenv("ZENODO_API_URL") or default_url).strip().rstrip("/")
        parsed = urlparse(url)
        if parsed.scheme and parsed.netloc and not parsed.path.strip("/"):
            url = f"{url}/api/deposit/depositions"
        return url

    @staticmethod
    def _response_error_details(response, fallback_url: str = "") -> str:
        try:
            return str(response.json())
        except ValueError:
            text = (getattr(response, "text", None) or "").strip()
            if not text:
                raw = getattr(response, "content", b"") or b""
                if isinstance(raw, (bytes, bytearray)):
                    text = raw.decode("utf-8", errors="replace").strip()
                else:
                    text = str(raw)
            snippet = " ".join(text.split())[:200] or "<empty response body>"
            target = getattr(response, "url", None) or fallback_url
            return f"HTTP {getattr(response, 'status_code', '?')} ({target}): {snippet}"

    @classmethod
    def _parse_json(cls, response, action: str, fallback_url: str = "") -> dict | list:
        try:
            return response.json()
        except ValueError as exc:
            details = cls._response_error_details(response, fallback_url=fallback_url)
            raise Exception(f"Invalid JSON response while trying to {action}: {details}") from exc

    def get_zenodo_access_token(self):
        return os.getenv("ZENODO_ACCESS_TOKEN") or None

    def __init__(self):
        super().__init__(ZenodoRepository())
        self.ZENODO_ACCESS_TOKEN = self.get_zenodo_access_token()
        self.ZENODO_API_URL = self.get_zenodo_url()
        self.headers = {"Content-Type": "application/json"}
        self.params = {"access_token": self.ZENODO_ACCESS_TOKEN}

    def test_connection(self) -> bool:
        """
        Test the connection with Zenodo.

        Returns:
            bool: True if the connection is successful, False otherwise.
        """
        try:
            response = requests.get(self.ZENODO_API_URL, params=self.params, headers=self.headers)
        except requests.RequestException as exc:
            logger.warning("Zenodo connection check failed: %s", exc)
            return False
        return response.status_code == 200

    def test_full_connection(self) -> Response:
        """
        Test the connection with Zenodo by creating a deposition, uploading an empty test file, and deleting the
        deposition.

        Returns:
            bool: True if the connection, upload, and deletion are successful, False otherwise.
        """

        success = True
        messages = []  # List to store messages

        # Create a test file
        working_dir = resolve_writable_dir(os.getenv("WORKING_DIR", ""))
        file_path = os.path.join(working_dir, "test_file.txt")
        with open(file_path, "w") as f:
            f.write("This is a test file with some content.")

        try:
            # Step 1: Create a deposition on Zenodo
            data = {
                "metadata": {
                    "title": "Test Deposition",
                    "upload_type": "dataset",
                    "description": "This is a test deposition created via Zenodo API",
                    "creators": [{"name": "John Doe"}],
                }
            }

            try:
                response = requests.post(
                    self.ZENODO_API_URL,
                    json=data,
                    params=self.params,
                    headers=self.headers,
                    timeout=15,
                )
            except requests.RequestException as exc:
                logger.warning("Zenodo connection check failed: %s", exc)
                return jsonify(
                    {
                        "success": False,
                        "messages": [
                            "Failed to create test deposition on Zenodo. " f"Response code: connection error ({exc})"
                        ],
                    }
                )

            if response.status_code != 201:
                return jsonify(
                    {
                        "success": False,
                        "messages": [
                            f"Failed to create test deposition on Zenodo. Response code: {response.status_code}"
                        ],
                    }
                )

            deposition_id = response.json()["id"]

            # Step 2: Upload a test file to the deposition
            data = {"name": "test_file.txt"}
            publish_url = f"{self.ZENODO_API_URL}/{deposition_id}/files"
            with open(file_path, "rb") as file:
                response = requests.post(
                    publish_url,
                    params=self.params,
                    data=data,
                    files={"file": file},
                    timeout=15,
                )

            logger.info(f"Publish URL: {publish_url}")
            logger.info(f"Response Status Code: {response.status_code}")
            logger.info(f"Response Content: {response.content}")

            if response.status_code != 201:
                messages.append(f"Failed to upload test file to Zenodo. Response code: {response.status_code}")
                success = False

            # Step 3: Delete the deposition
            response = requests.delete(
                f"{self.ZENODO_API_URL}/{deposition_id}",
                params=self.params,
            )

            if response.status_code != 204:
                messages.append(f"Failed to delete test deposition on Zenodo. Response code: {response.status_code}")
                success = False
        finally:
            if os.path.exists(file_path):
                os.remove(file_path)

        return jsonify({"success": success, "messages": messages})

    def get_all_depositions(self) -> dict:
        """
        Get all depositions from Zenodo.

        Returns:
            dict: The response in JSON format with the depositions.
        """
        response = requests.get(self.ZENODO_API_URL, params=self.params, headers=self.headers)
        if response.status_code != 200:
            details = self._response_error_details(response, fallback_url=self.ZENODO_API_URL)
            raise Exception(f"Failed to get depositions: {details}")
        return self._parse_json(response, "get depositions", fallback_url=self.ZENODO_API_URL)

    def build_metadata_payload(self, dataset: DataSet) -> dict:
        """Build the Zenodo/Fakenodo metadata envelope for a dataset."""
        publication_type = dataset.ds_meta_data.publication_type.value
        metadata = {
            "title": dataset.ds_meta_data.title,
            "upload_type": "dataset" if publication_type == "none" else "publication",
            **({"publication_type": publication_type} if publication_type != "none" else {}),
            "description": dataset.ds_meta_data.description,
            "creators": [
                {
                    "name": author.name,
                    **({"affiliation": author.affiliation} if author.affiliation else {}),
                    **({"orcid": author.orcid} if author.orcid else {}),
                }
                for author in dataset.ds_meta_data.authors
            ],
            "keywords": (
                [tag.strip() for tag in dataset.ds_meta_data.tags.split(",") if tag.strip()]
                + [self._dataset_keyword(dataset)]
                if dataset.ds_meta_data.tags
                else [self._dataset_keyword(dataset)]
            ),
            "access_right": "open",
            "license": "CC-BY-4.0",
        }
        return {"metadata": metadata}

    def get_fakenodo_deposition(self, dataset: DataSet) -> dict:
        deposition_id = dataset.ds_meta_data.deposition_id
        doi = dataset.ds_meta_data.dataset_doi
        if deposition_id and os.getenv("ZENODO_API_URL"):
            try:
                url = f"{self.ZENODO_API_URL}/{deposition_id}"
                response = requests.get(url, params=self.params, headers=self.headers, timeout=3)
                response.raise_for_status()
                record = response.json()
                if isinstance(record, dict) and record.get("doi") == doi:
                    return record
            except (requests.RequestException, ValueError):
                logger.info("Using SongHub metadata for FakeNodo deposition %s", deposition_id)

        return {
            "id": deposition_id,
            "doi": doi,
            "source": "SongHub",
            **self.build_metadata_payload(dataset),
            "files": [file.name for file in dataset.files()],
        }

    def create_new_deposition(self, dataset: DataSet) -> dict:
        """
        Create a new deposition in Zenodo.

        Args:
            dataset (DataSet): The DataSet object containing the metadata of the deposition.

        Returns:
            dict: The response in JSON format with the details of the created deposition.
        """

        logger.info("Dataset sending to Zenodo...")
        logger.info(f"Publication type...{dataset.ds_meta_data.publication_type.value}")

        data = self.build_metadata_payload(dataset)

        response = requests.post(self.ZENODO_API_URL, params=self.params, json=data, headers=self.headers)
        if response.status_code != 201:
            details = self._response_error_details(response, fallback_url=self.ZENODO_API_URL)
            raise Exception(f"Failed to create deposition. Error details: {details}")
        return self._parse_json(response, "create deposition", fallback_url=self.ZENODO_API_URL)

    @staticmethod
    def _dataset_keyword(dataset: DataSet) -> str:
        return "songhub" if dataset.dataset_type == "song" else "uvlhub"

    def upload_file(self, dataset: DataSet, deposition_id: int, feature_model, user=None) -> dict:
        """
        Upload a file to a deposition in Zenodo.

        Args:
            deposition_id (int): The ID of the deposition in Zenodo.
            feature_model (FeatureModel): The FeatureModel object representing the feature model.
            user (FeatureModel): The User object representing the file owner.

        Returns:
            dict: The response in JSON format with the details of the uploaded file.
        """
        filename = getattr(feature_model, "name", None)
        if not filename:
            filename = feature_model.fm_meta_data.uvl_filename
        data = {"name": filename}
        if user is not None:
            user_id = user.id
        elif getattr(dataset, "user_id", None) is not None:
            user_id = dataset.user_id
        elif current_user and getattr(current_user, "is_authenticated", False):
            user_id = current_user.id
        else:
            user_id = None

        file_path = os.path.join(uploads_folder_name(), f"user_{str(user_id)}", f"dataset_{dataset.id}", filename)
        if not os.path.isfile(file_path):
            alt_path = os.path.join(dataset_directory(user_id, dataset.id), filename)
            if os.path.isfile(alt_path):
                file_path = alt_path

        publish_url = f"{self.ZENODO_API_URL}/{deposition_id}/files"
        with open(file_path, "rb") as file:
            response = requests.post(publish_url, params=self.params, data=data, files={"file": file})
        if response.status_code != 201:
            details = self._response_error_details(response, fallback_url=publish_url)
            raise Exception(f"Failed to upload files. Error details: {details}")
        return self._parse_json(response, "upload files", fallback_url=publish_url)

    def synchronize_dataset(self, dataset: DataSet) -> dict:
        """Create, upload and publish any dataset implementation.

        Both UVL FeatureModels and SongDataset files expose a ``files()`` API,
        so Zenodo remains shared infrastructure rather than a domain service.
        """

        previous_doi = dataset.ds_meta_data.dataset_doi
        deposition = self.create_new_deposition(dataset)
        deposition_id = deposition["id"]
        for file in dataset.files():
            self.upload_file(dataset, deposition_id, file)
        publish_resp = self.publish_deposition(deposition_id)
        doi = self.get_doi(deposition_id) or (publish_resp or {}).get("doi")
        dataset.ds_meta_data.deposition_id = deposition_id
        dataset.ds_meta_data.dataset_doi = doi
        from app import db

        self._remember_doi(previous_doi, doi)
        db.session.commit()
        return {"status": "synchronized", "deposition_id": deposition_id, "doi": doi}

    def update_deposition_metadata(self, dataset: DataSet) -> dict:
        """Update metadata on an existing deposition without minting a new DOI."""
        deposition_id = dataset.ds_meta_data.deposition_id
        if not deposition_id:
            raise ValueError("Dataset has no deposition_id")

        response = requests.put(
            f"{self.ZENODO_API_URL}/{deposition_id}",
            params=self.params,
            json=self.build_metadata_payload(dataset),
            headers=self.headers,
            timeout=15,
        )
        if response.status_code == 404 and dataset.has_fakenodo_doi():
            return self.synchronize_dataset(dataset)
        if response.status_code not in (200, 201, 202, 405):
            raise Exception(f"Failed to update deposition metadata: {response.status_code}")

        return {
            "status": "synchronized",
            "deposition_id": deposition_id,
            "doi": dataset.ds_meta_data.dataset_doi,
        }

    def create_new_version(self, dataset: DataSet) -> dict:
        """Create a new Zenodo/Fakenodo version, upload current files, publish and record DOI mapping."""
        old_deposition_id = dataset.ds_meta_data.deposition_id
        if not old_deposition_id:
            raise ValueError("Dataset has no deposition_id")
        old_doi = dataset.ds_meta_data.dataset_doi

        newversion_url = f"{self.ZENODO_API_URL}/{old_deposition_id}/actions/newversion"
        response = requests.post(
            newversion_url,
            params=self.params,
            json=self.build_metadata_payload(dataset),
            headers=self.headers,
            timeout=15,
        )
        if response.status_code == 404 and dataset.has_fakenodo_doi():
            return {**self.synchronize_dataset(dataset), "previous_doi": old_doi}
        if response.status_code not in (200, 201, 202):
            details = self._response_error_details(response, fallback_url=newversion_url)
            raise Exception(f"Failed to create new version: {response.status_code} ({details})")

        body = self._parse_json(response, "create new version", fallback_url=newversion_url) or {}
        latest_draft = ((body.get("links") or {}).get("latest_draft") or "").rstrip("/")
        tail = latest_draft.rsplit("/", 1)[-1] if latest_draft else ""
        new_deposition_id = int(tail) if tail.isdigit() else body["id"]

        put_resp = requests.put(
            f"{self.ZENODO_API_URL}/{new_deposition_id}",
            params=self.params,
            json=self.build_metadata_payload(dataset),
            headers=self.headers,
            timeout=15,
        )
        if put_resp.status_code not in (200, 201, 202, 405):
            raise Exception(f"Failed to update new version metadata: {put_resp.status_code}")

        for file in dataset.files():
            self.upload_file(dataset, new_deposition_id, file)

        publish_resp = self.publish_deposition(new_deposition_id)
        new_doi = self.get_doi(new_deposition_id) or (publish_resp or {}).get("doi")

        dataset.ds_meta_data.deposition_id = new_deposition_id
        if new_doi:
            dataset.ds_meta_data.dataset_doi = new_doi

        from app import db

        self._remember_doi(old_doi, new_doi)
        db.session.commit()
        return {
            "status": "synchronized",
            "deposition_id": new_deposition_id,
            "doi": dataset.ds_meta_data.dataset_doi,
            "previous_doi": old_doi,
        }

    @staticmethod
    def _remember_doi(previous_doi: str | None, doi: str | None) -> None:
        if not previous_doi or not doi or previous_doi == doi:
            return

        from app import db

        if not DOIMapping.query.filter_by(dataset_doi_old=previous_doi).update({"dataset_doi_new": doi}):
            db.session.add(DOIMapping(dataset_doi_old=previous_doi, dataset_doi_new=doi))

    def publish_deposition(self, deposition_id: int) -> dict:
        """
        Publish a deposition in Zenodo.

        Args:
            deposition_id (int): The ID of the deposition in Zenodo.

        Returns:
            dict: The response in JSON format with the details of the published deposition.
        """
        publish_url = f"{self.ZENODO_API_URL}/{deposition_id}/actions/publish"
        response = requests.post(publish_url, params=self.params, headers=self.headers)
        if response.status_code != 202:
            details = self._response_error_details(response, fallback_url=publish_url)
            raise Exception(f"Failed to publish deposition: {details}")
        return self._parse_json(response, "publish deposition", fallback_url=publish_url)

    def get_deposition(self, deposition_id: int) -> dict:
        """
        Get a deposition from Zenodo.

        Args:
            deposition_id (int): The ID of the deposition in Zenodo.

        Returns:
            dict: The response in JSON format with the details of the deposition.
        """
        deposition_url = f"{self.ZENODO_API_URL}/{deposition_id}"
        response = requests.get(deposition_url, params=self.params, headers=self.headers)
        if response.status_code != 200:
            details = self._response_error_details(response, fallback_url=deposition_url)
            raise Exception(f"Failed to get deposition: {details}")
        return self._parse_json(response, "get deposition", fallback_url=deposition_url)

    def get_doi(self, deposition_id: int) -> str:
        """
        Get the DOI of a deposition from Zenodo.

        Args:
            deposition_id (int): The ID of the deposition in Zenodo.

        Returns:
            str: The DOI of the deposition.
        """
        return self.get_deposition(deposition_id).get("doi")
