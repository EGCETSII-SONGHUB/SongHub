"""Writable storage path helpers for dataset uploads and temporary files."""

import os
import tempfile

from splent_framework.configuration.configuration import uploads_folder_name


def _can_create_or_write(directory: str) -> bool:
    """Return True when ``directory`` exists and is writable, or its nearest ancestor can create it."""
    current = os.path.abspath(directory)
    while not os.path.exists(current):
        parent = os.path.dirname(current)
        if parent == current:
            return False
        current = parent
    return os.path.isdir(current) and os.access(current, os.W_OK | os.X_OK)


def resolve_writable_dir(preferred: str | None = None) -> str:
    """Return ``preferred`` when writable, falling back to CWD or the OS temp directory."""
    if preferred and _can_create_or_write(preferred):
        return preferred
    if _can_create_or_write("."):
        return ""
    return tempfile.gettempdir()


def resolve_uploads_root(working_dir: str | None = None) -> str:
    """Resolve a writable uploads root directory, honouring ``WORKING_DIR`` and ``UPLOADS_DIR``."""
    uploads_dir = uploads_folder_name()
    if os.path.isabs(uploads_dir) and _can_create_or_write(uploads_dir):
        return uploads_dir

    raw_working_dir = os.getenv("WORKING_DIR", "") if working_dir is None else working_dir
    primary = os.path.join(raw_working_dir, uploads_dir) if raw_working_dir else uploads_dir
    if _can_create_or_write(primary):
        return primary

    if raw_working_dir and _can_create_or_write(uploads_dir):
        return uploads_dir

    return os.path.join(tempfile.gettempdir(), "songhub_uploads")


def dataset_directory(user_id: int, dataset_id: int, working_dir: str | None = None) -> str:
    """Return the writable directory for a dataset's persisted files."""
    return os.path.join(resolve_uploads_root(working_dir=working_dir), f"user_{user_id}", f"dataset_{dataset_id}")


def user_temp_directory(user_id: int) -> str:
    """Return the writable temporary upload directory for a user."""
    primary = os.path.join(uploads_folder_name(), "temp", str(user_id))
    if _can_create_or_write(primary):
        return primary
    return os.path.join(resolve_uploads_root(), "temp", str(user_id))
