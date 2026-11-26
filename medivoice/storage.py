"""
Secure file storage (replaces Amazon S3 for local deployments)
==============================================================
Audio files are written below ``STORAGE_DIR/<patient_id>/`` and, when
``ENCRYPT_AT_REST`` is enabled, encrypted with Fernet (AES-128-CBC with an
HMAC-SHA256 integrity tag).  The key is generated on first run and kept in
``instance/secret.key`` (never committed to Git).

Only server-generated file names are ever used on disk, so a malicious
upload name such as ``../../etc/passwd`` cannot escape the storage folder.
"""
import os
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path

from cryptography.fernet import Fernet


class SecureStorage:
    """Store, read and delete audio files - optionally encrypted at rest."""

    def __init__(self, root, key_file, encrypt=True):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.encrypt = encrypt
        self._fernet = Fernet(self._load_or_create_key(Path(key_file))) if encrypt else None

    @staticmethod
    def _load_or_create_key(key_file):
        if key_file.exists():
            return key_file.read_bytes().strip()
        key_file.parent.mkdir(parents=True, exist_ok=True)
        key = Fernet.generate_key()
        key_file.write_bytes(key)
        os.chmod(key_file, 0o600)  # owner read/write only
        return key

    def _resolve(self, relative_path):
        """Map a stored relative path to an absolute one, refusing traversal."""
        path = (self.root / relative_path).resolve()
        if self.root.resolve() not in path.parents:
            raise ValueError("Invalid storage path")
        return path

    def save(self, patient_id, data, extension):
        """Persist ``data`` (bytes) and return the relative stored path."""
        folder = self.root / patient_id
        folder.mkdir(parents=True, exist_ok=True)
        name = f"{uuid.uuid4().hex}.{extension}{'.enc' if self.encrypt else ''}"
        payload = self._fernet.encrypt(data) if self.encrypt else data
        (folder / name).write_bytes(payload)
        return f"{patient_id}/{name}"

    def read(self, relative_path):
        """Return the original (decrypted) bytes of a stored file."""
        raw = self._resolve(relative_path).read_bytes()
        return self._fernet.decrypt(raw) if relative_path.endswith(".enc") else raw

    @contextmanager
    def as_temp_file(self, relative_path, suffix):
        """Yield a temporary *plain* copy (needed by the speech engine).

        The temporary file is deleted as soon as the ``with`` block exits,
        so decrypted audio never stays on disk.
        """
        fd, tmp = tempfile.mkstemp(suffix=f".{suffix}")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(self.read(relative_path))
            yield tmp
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def delete(self, relative_path):
        try:
            self._resolve(relative_path).unlink()
        except FileNotFoundError:
            pass
