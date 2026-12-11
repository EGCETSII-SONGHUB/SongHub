from fakenodo.repository import Deposition


class DepositionService:

    @staticmethod
    def get_all_depositions(*args, **kwargs) -> list[dict]:
        return Deposition.find_all_depositions()

    @staticmethod
    def get_deposition_by_id(id: int, *args, **kwargs) -> dict | None:
        return Deposition.find_depositon_by_id(id)

    @staticmethod
    def create_new_deposition(metadata, *args, **kwargs):
        deposition_id = Deposition.create_deposition(metadata)

        return {"id": deposition_id}

    @staticmethod
    def update_metadata(id: int, metadata: dict) -> dict | None:
        return Deposition.update_metadata(id, metadata)

    @staticmethod
    def upload_file(id: int, file: str, *args, **kwargs) -> dict | None:
        return Deposition.add_file(id, file)

    @staticmethod
    def delete_deposition(id: int, *args, **kwargs) -> dict | None:
        return Deposition.delete_deposition(id)

    @staticmethod
    def publish_deposition(id: int, *args, **kwargs) -> dict | None:
        return Deposition.publish_deposition(id)

    @staticmethod
    def create_new_version(id: int, *args, **kwargs) -> dict | None:
        return Deposition.create_new_version(id)
