import json
import secrets
from contextlib import closing
from typing import Any

from fakenodo.database import get_connection


def init_db() -> None:
    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS depositions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            concept_doi TEXT,
            doi TEXT,
            version INTEGER NOT NULL,
            published INTEGER NOT NULL DEFAULT 0,
            metadata TEXT,
            files TEXT
        )
    """)

    conn.commit()
    conn.close()


class Deposition:

    @staticmethod
    def row_to_dict(row, *args, **kwargs):
        data = dict(row)

        data["metadata"] = json.loads(data["metadata"])
        data["files"] = json.loads(data["files"])

        return data

    @staticmethod
    def find_all_depositions(*args, **kwargs) -> list[dict]:
        conn = get_connection()

        rows = conn.execute("""
            SELECT *
            FROM depositions
        """).fetchall()

        conn.close()

        return [Deposition.row_to_dict(row) for row in rows]

    @staticmethod
    def find_depositon_by_id(id: int, *args, **kwargs) -> dict | None:
        conn = get_connection()

        row = conn.execute(
            """
                SELECT *
                FROM depositions
                WHERE id = ?
            """,
            (id,),
        ).fetchone()

        conn.close()

        return Deposition.row_to_dict(row) if row else None

    @staticmethod
    def _insert(conn, concept_doi, version, metadata, files) -> int:
        # Keep new IDs separate from the legacy sequence and exact in JSON.
        while True:
            deposition_id = (1 << 51) | secrets.randbits(51)
            row = conn.execute(
                """
                INSERT INTO depositions (id, concept_doi, version, metadata, files)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO NOTHING
                RETURNING id
                """,
                (deposition_id, concept_doi, version, metadata, files),
            ).fetchone()
            if row:
                return row["id"]

    @staticmethod
    def create_deposition(metadata, *args, **kwargs):
        with closing(get_connection()) as conn, conn:
            return Deposition._insert(conn, None, 1, json.dumps(metadata), json.dumps([]))

    @staticmethod
    def update_metadata(id: int, metadata: dict) -> dict | None:
        conn = get_connection()
        try:
            with conn:
                row = conn.execute(
                    "UPDATE depositions SET metadata = ? WHERE id = ? RETURNING *",
                    (json.dumps(metadata), id),
                ).fetchone()
            return Deposition.row_to_dict(row) if row else None
        finally:
            conn.close()

    @staticmethod
    def add_file(id: int, file: str, *args, **kwargs) -> dict | None:

        depostion: dict[Any] | None = Deposition.find_depositon_by_id(id)

        if depostion is None:
            return None

        files: list[str] = depostion["files"]

        files.append(file)

        conn = get_connection()

        conn.execute(
            """
                UPDATE depositions
                SET files = ?
                WHERE id = ?
            """,
            (json.dumps(files), id),
        )

        conn.commit()
        conn.close()

        return Deposition.find_depositon_by_id(id)

    @staticmethod
    def delete_deposition(id: int, *args, **kwargs) -> bool:
        conn = get_connection()

        cursor = conn.execute(
            """
            DELETE FROM depositions
            WHERE id = ?
            """,
            (id,),
        )

        conn.commit()
        conn.close()

        return cursor.rowcount > 0

    @staticmethod
    def generate_concept_doi(id: int, *args, **kwargs):
        return f"10.9999/fakenodo.{id}"

    @staticmethod
    def generate_doi(concept_doi: str, version: int, *args, **kwargs):
        return f"{concept_doi}.{version}"

    @staticmethod
    def publish_deposition(id: int, *args, **kwargs) -> dict | None:

        deposition = Deposition.find_depositon_by_id(id)

        if deposition is None:
            return None

        concept_doi = deposition["concept_doi"] or Deposition.generate_concept_doi(id)

        doi = Deposition.generate_doi(concept_doi, version=deposition["version"])

        conn = get_connection()

        conn.execute(
            """
            UPDATE depositions
            SET
                concept_doi = ?,
                doi = ?,
                published = 1
            WHERE id = ?
            """,
            (concept_doi, doi, id),
        )

        conn.commit()
        conn.close()

        return Deposition.find_depositon_by_id(id)

    @staticmethod
    def create_new_version(id: int, *args, **kwargs) -> dict | None:
        with closing(get_connection()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            deposition = conn.execute("SELECT * FROM depositions WHERE id = ?", (id,)).fetchone()
            if deposition is None:
                return None
            concept_doi = deposition["concept_doi"] or Deposition.generate_concept_doi(id)
            max_version = conn.execute(
                "SELECT COALESCE(MAX(version), ?) FROM depositions WHERE concept_doi = ?",
                (deposition["version"], concept_doi),
            ).fetchone()[0]
            new_id = Deposition._insert(conn, concept_doi, max_version + 1, deposition["metadata"], deposition["files"])
        return Deposition.find_depositon_by_id(new_id)
