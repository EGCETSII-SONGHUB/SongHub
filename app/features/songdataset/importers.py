"""Shared contract for song CSV importers (ZIP, GitHub). Issue #182."""

MAX_IMPORT_BYTES = 50 * 1024 * 1024  # same limit as the Dropzone (50 MB)


class SongImportError(ValueError):
    """Raised when an importer cannot produce exactly one CSV."""
