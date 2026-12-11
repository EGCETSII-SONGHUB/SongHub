from importlib import import_module

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_migration_separates_duplicate_fakenodo_links_without_reassigning_the_old_url():
    migration = import_module("migrations.versions.003_unique_dataset_dois")
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    table = sa.Table(
        "ds_meta_data",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("dataset_doi", sa.String(120)),
        sa.Column("deposition_id", sa.Integer),
    )
    metadata.create_all(engine)

    with engine.begin() as connection:
        original = "10.9999/fakenodo.1.1"
        fresh = f"10.9999/fakenodo.{2**51}.1"
        rows = [
            (6, original, 1),
            (7, original, 1),
            (8, original, 1),
            (9, fresh, 2**51),
            (10, "10.5281/zenodo.4", 4),
            (11, None, None),
        ]
        connection.execute(table.insert(), [dict(zip(table.columns.keys(), row)) for row in rows])
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()

        assert connection.execute(table.select().order_by(table.c.id)).all() == [
            (6, original, None),
            (7, "10.9999/fakenodo.legacy-7.1", None),
            (8, "10.9999/fakenodo.legacy-8.1", None),
            *rows[3:],
        ]
        with pytest.raises(sa.exc.IntegrityError):
            connection.execute(table.insert().values(id=12, dataset_doi=original))
