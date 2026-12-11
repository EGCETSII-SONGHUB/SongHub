"""Separate reused FakeNodo DOIs and make room for random deposition IDs."""

import re

import sqlalchemy as sa
from alembic import op

revision = "003_unique_dataset_dois"
down_revision = "3b9e5d27c4f0"
branch_labels = None
depends_on = None

legacy_doi = re.compile(r"10\.9999/fakenodo\.([0-9]+)\.[0-9]+", re.IGNORECASE)


def upgrade():
    connection = op.get_bind()
    metadata = sa.table(
        "ds_meta_data",
        sa.column("id", sa.Integer),
        sa.column("dataset_doi", sa.String),
        sa.column("deposition_id", sa.Integer),
    )
    existing_dois = set()
    rows = connection.execute(
        sa.select(metadata.c.id, metadata.c.dataset_doi)
        .where(metadata.c.dataset_doi.is_not(None))
        .order_by(metadata.c.id)
    ).all()
    for metadata_id, doi in rows:
        match = legacy_doi.fullmatch(doi)
        if match and int(match.group(1)) < (1 << 51):
            # Reused numeric IDs cannot identify the original remote record.
            # Keep the existing public URL on the first dataset in each group.
            new_doi = doi if doi.lower() not in existing_dois else f"10.9999/fakenodo.legacy-{metadata_id}.1"
            connection.execute(
                metadata.update().where(metadata.c.id == metadata_id).values(dataset_doi=new_doi, deposition_id=None)
            )
        existing_dois.add(doi.lower())

    with op.batch_alter_table("ds_meta_data") as batch:
        batch.alter_column("deposition_id", existing_type=sa.Integer(), type_=sa.BigInteger(), existing_nullable=True)
        batch.add_column(
            sa.Column(
                "fakenodo_doi",
                sa.String(120),
                sa.Computed("CASE WHEN LOWER(dataset_doi) LIKE '10.9999/fakenodo.%' THEN LOWER(dataset_doi) END"),
            )
        )
        batch.create_unique_constraint("uq_ds_meta_data_fakenodo_doi", ["fakenodo_doi"])


def downgrade():
    with op.batch_alter_table("ds_meta_data") as batch:
        batch.drop_constraint("uq_ds_meta_data_fakenodo_doi", type_="unique")
        batch.drop_column("fakenodo_doi")
    # Keep repaired DOI assignments and the wider column for new deposition IDs.
