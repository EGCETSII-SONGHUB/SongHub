import os
from datetime import datetime
from enum import Enum
from urllib.parse import urlparse

from flask import has_request_context, request
from sqlalchemy import Enum as SQLAlchemyEnum

from app import db


class PublicationType(Enum):
    NONE = "none"
    ANNOTATION_COLLECTION = "annotationcollection"
    BOOK = "book"
    BOOK_SECTION = "section"
    CONFERENCE_PAPER = "conferencepaper"
    DATA_MANAGEMENT_PLAN = "datamanagementplan"
    JOURNAL_ARTICLE = "article"
    PATENT = "patent"
    PREPRINT = "preprint"
    PROJECT_DELIVERABLE = "deliverable"
    PROJECT_MILESTONE = "milestone"
    PROPOSAL = "proposal"
    REPORT = "report"
    SOFTWARE_DOCUMENTATION = "softwaredocumentation"
    TAXONOMIC_TREATMENT = "taxonomictreatment"
    TECHNICAL_NOTE = "technicalnote"
    THESIS = "thesis"
    WORKING_PAPER = "workingpaper"
    OTHER = "other"


class Author(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    affiliation = db.Column(db.String(120))
    orcid = db.Column(db.String(120))
    ds_meta_data_id = db.Column(db.Integer, db.ForeignKey("ds_meta_data.id"))
    fm_meta_data_id = db.Column(db.Integer, db.ForeignKey("fm_meta_data.id"))

    def to_dict(self):
        return {"name": self.name, "affiliation": self.affiliation, "orcid": self.orcid}


class DSMetrics(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    number_of_models = db.Column(db.String(120))
    number_of_features = db.Column(db.String(120))

    def __repr__(self):
        return f"DSMetrics<models={self.number_of_models}, features={self.number_of_features}>"


class DSMetaData(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    deposition_id = db.Column(db.BigInteger)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    publication_type = db.Column(SQLAlchemyEnum(PublicationType), nullable=False)
    publication_doi = db.Column(db.String(120))
    dataset_doi = db.Column(db.String(120))
    fakenodo_doi = db.Column(
        db.String(120),
        db.Computed("CASE WHEN LOWER(dataset_doi) LIKE '10.9999/fakenodo.%' THEN LOWER(dataset_doi) END"),
        unique=True,
    )
    tags = db.Column(db.String(120))
    ds_metrics_id = db.Column(db.Integer, db.ForeignKey("ds_metrics.id"))
    ds_metrics = db.relationship("DSMetrics", uselist=False, backref="ds_meta_data", cascade="all, delete")
    authors = db.relationship("Author", backref="ds_meta_data", lazy=True, cascade="all, delete")


class BaseDataset(db.Model):
    """Common persisted dataset metadata shared by every supported domain."""

    __tablename__ = "data_set"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    dataset_type = db.Column(db.String(32), nullable=False, default="uvl", index=True)

    ds_meta_data_id = db.Column(db.Integer, db.ForeignKey("ds_meta_data.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    ds_meta_data = db.relationship("DSMetaData", backref=db.backref("data_set", uselist=False))

    __mapper_args__ = {
        "polymorphic_on": dataset_type,
        "polymorphic_identity": "base",
    }

    def name(self):
        return self.ds_meta_data.title

    def files(self):
        return []

    def delete(self):
        db.session.delete(self)
        db.session.commit()

    def get_cleaned_publication_type(self):
        return self.ds_meta_data.publication_type.name.replace("_", " ").title()

    def _resolve_zenodo_url(self, live_segment: str, env_aware_default: bool) -> str | None:
        if not (self.ds_meta_data.dataset_doi and self.ds_meta_data.deposition_id):
            return None
        api_url = (os.getenv("ZENODO_API_URL") or "").strip().rstrip("/")
        if api_url:
            if "sandbox.zenodo.org" in api_url:
                return f"https://sandbox.zenodo.org/records/{self.ds_meta_data.deposition_id}"
            if "zenodo.org" in api_url:
                return f"https://zenodo.org/{live_segment}/{self.ds_meta_data.deposition_id}"
            public_url = api_url.replace("fakenodo:5000", "localhost:5001")
            parsed = urlparse(public_url)
            if parsed.scheme and parsed.netloc and not parsed.path.strip("/"):
                public_url = f"{public_url}/api/deposit/depositions"
            return f"{public_url}/{self.ds_meta_data.deposition_id}"
        if env_aware_default and os.getenv("FLASK_ENV", "development") != "production":
            return f"https://sandbox.zenodo.org/records/{self.ds_meta_data.deposition_id}"
        return f"https://zenodo.org/{live_segment}/{self.ds_meta_data.deposition_id}"

    def get_zenodo_url(self):
        return BaseDataset._resolve_zenodo_url(self, live_segment="record", env_aware_default=False)

    def has_fakenodo_doi(self) -> bool:
        doi = self.ds_meta_data.dataset_doi or ""
        return doi.partition("/")[2].startswith("fakenodo.")

    def get_zenodo_record_url(self):
        return BaseDataset._resolve_zenodo_url(self, live_segment="records", env_aware_default=True)

    def get_files_count(self):
        return len(self.files())

    def get_file_total_size(self):
        return sum(file.size for file in self.files())

    def get_file_total_size_for_human(self):
        from app.features.dataset.services import SizeService

        return SizeService().get_human_readable_size(self.get_file_total_size())

    def get_uvlhub_doi(self):
        from app.features.dataset.services import DataSetService

        return DataSetService().get_uvlhub_doi(self)

    def to_dict(self):
        base_url = request.host_url.rstrip("/") if has_request_context() else ""
        return {
            "title": self.ds_meta_data.title,
            "id": self.id,
            "created_at": self.created_at,
            "created_at_timestamp": int(self.created_at.timestamp()),
            "description": self.ds_meta_data.description,
            "authors": [author.to_dict() for author in self.ds_meta_data.authors],
            "publication_type": self.get_cleaned_publication_type(),
            "publication_doi": self.ds_meta_data.publication_doi,
            "dataset_doi": self.ds_meta_data.dataset_doi,
            "tags": self.ds_meta_data.tags.split(",") if self.ds_meta_data.tags else [],
            "url": self.get_uvlhub_doi(),
            "download": f"{base_url}/dataset/download/{self.id}",
            "zenodo": self.get_zenodo_url(),
            "dataset_type": self.dataset_type,
            "files": [file.to_dict() for file in self.files()],
            "files_count": self.get_files_count(),
            "total_size_in_bytes": self.get_file_total_size(),
            "total_size_in_human_format": self.get_file_total_size_for_human(),
        }

    def __repr__(self):
        return f"BaseDataset<{self.id}>"


class UVLDataset(BaseDataset):
    """UVL dataset specialization kept compatible with the legacy model."""

    __mapper_args__ = {"polymorphic_identity": "uvl"}

    feature_models = db.relationship("FeatureModel", backref="data_set", lazy=True, cascade="all, delete")

    def files(self):
        return [file for fm in self.feature_models for file in fm.files]

    def get_files_count(self):
        return sum(len(fm.files) for fm in self.feature_models)

    def get_file_total_size(self):
        return sum(file.size for fm in self.feature_models for file in fm.files)


# Compatibility name retained for existing UVL callers and integrations.
DataSet = UVLDataset


class DSDownloadRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    dataset_id = db.Column(db.Integer, db.ForeignKey("data_set.id"))
    download_date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    download_cookie = db.Column(db.String(36), nullable=False)  # Assuming UUID4 strings

    def __repr__(self):
        return (
            f"<Download id={self.id} "
            f"dataset_id={self.dataset_id} "
            f"date={self.download_date} "
            f"cookie={self.download_cookie}>"
        )


class DSViewRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    dataset_id = db.Column(db.Integer, db.ForeignKey("data_set.id"))
    view_date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    view_cookie = db.Column(db.String(36), nullable=False)  # Assuming UUID4 strings

    def __repr__(self):
        return f"<View id={self.id} dataset_id={self.dataset_id} date={self.view_date} cookie={self.view_cookie}>"


class DOIMapping(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    dataset_doi_old = db.Column(db.String(120))
    dataset_doi_new = db.Column(db.String(120))
