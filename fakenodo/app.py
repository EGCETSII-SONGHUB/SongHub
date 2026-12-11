from flask import Flask, request
from werkzeug.exceptions import HTTPException

from fakenodo.repository import init_db
from fakenodo.service import DepositionService

app = Flask(__name__)
app.json.ensure_ascii = False
app.url_map.strict_slashes = False

init_db()


@app.errorhandler(HTTPException)
def handle_http_exception(exc: HTTPException):
    return {"error": exc.description, "status": exc.code}, exc.code


@app.errorhandler(Exception)
def handle_unexpected_exception(exc: Exception):
    app.logger.error("FakeNodo request failed", exc_info=exc)
    return {"error": "Internal server error", "status": 500}, 500


@app.get("/health")
def health():
    return ({"status": "ok", "service": "fakenodo"}, 200)


@app.post("/api/deposit/depositions")
def create_deposit():
    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict) or not isinstance(payload.get("metadata", {}), dict):
        return {"error": "metadata must be an object"}, 400
    metadata = payload.get("metadata", {})

    return DepositionService.create_new_deposition(metadata), 201


@app.post("/api/deposit/depositions/<int:id>/files")
def upload_files(id):
    file = request.files.get("file")

    if file is None:
        return {"error": "file is required"}, 400

    deposition = DepositionService.upload_file(id, file.filename)

    if not deposition:
        return {"error": "Not found"}, 404

    return {"filename": file.filename}, 201


@app.post("/api/deposit/depositions/<int:id>/actions/publish")
def publish(id):
    deposition = DepositionService.publish_deposition(id)

    if not deposition:
        return {"error": "Not found"}, 404

    return deposition, 202


@app.post("/api/deposit/depositions/<int:id>/actions/newversion")
def new_version(id):
    deposition = DepositionService.create_new_version(id)

    if not deposition:
        return {"error": "Not found"}, 404

    return deposition, 202


@app.get("/api/deposit/depositions/<int:id>")
def get_deposition(id):
    deposition = DepositionService.get_deposition_by_id(id)
    if not deposition:
        return {"error": "Not found"}, 404

    return deposition, 200


@app.put("/api/deposit/depositions/<int:id>")
def update_deposition(id):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("metadata"), dict):
        return {"error": "metadata must be an object"}, 400
    deposition = DepositionService.update_metadata(id, payload["metadata"])
    if deposition is None:
        return {"error": "Not found"}, 404
    return deposition, 200


@app.get("/api/deposit/depositions")
def get_depositions():
    return DepositionService.get_all_depositions(), 200


@app.delete("/api/deposit/depositions/<int:id>")
def delete_deposition(id):

    deleted = DepositionService.delete_deposition(id)

    if not deleted:
        return {"error": "Not found"}, 404

    return "", 204
