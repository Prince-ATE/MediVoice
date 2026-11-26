"""Shared pytest fixtures: an isolated app, database and logged-in clients."""
import io
import time

import pytest

from medivoice import create_app, db
from medivoice.auth import hash_password
from medivoice.config import TestConfig

ADMIN = ("admin@test.local", "AdminPass1")
DOCTOR = ("doctor@test.local", "DoctorPass1")
DOCTOR2 = ("other@test.local", "OtherPass1")


@pytest.fixture()
def app(tmp_path):
    class Cfg(TestConfig):
        INSTANCE_DIR = tmp_path
        DATABASE_PATH = tmp_path / "test.db"
        STORAGE_DIR = tmp_path / "storage"
        ADMIN_EMAIL = ADMIN[0]
        ADMIN_PASSWORD = ADMIN[1]

    application = create_app(Cfg)
    conn = db.connect(Cfg.DATABASE_PATH)
    db.create_user(conn, "Dr Test", DOCTOR[0], hash_password(DOCTOR[1]), "doctor")
    db.create_user(conn, "Dr Other", DOCTOR2[0], hash_password(DOCTOR2[1]), "doctor")
    conn.close()
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, creds):
    return client.post("/login", data={"email": creds[0], "password": creds[1]})


@pytest.fixture()
def doctor(client):
    login(client, DOCTOR)
    return client


@pytest.fixture()
def admin(app):
    c = app.test_client()
    login(c, ADMIN)
    return c


def fake_audio(name="consult.mp3", size=2048):
    return (io.BytesIO(b"ID3" + b"\0" * size), name)


def wait_for(app, audio_id, timeout=20):
    """Poll the database until the pipeline finishes."""
    conn = db.connect(app.config["DATABASE_PATH"])
    try:
        for _ in range(int(timeout / 0.1)):
            status = db.get_audio(conn, audio_id)["status"]
            if status in ("COMPLETED", "ERROR"):
                return status
            time.sleep(0.1)
        return status
    finally:
        conn.close()
