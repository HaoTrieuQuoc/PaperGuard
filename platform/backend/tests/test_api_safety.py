"""API input checks and the References worker staying alive (no LayoutNet needed)."""
import threading

import fitz
import pytest
from fastapi.testclient import TestClient

from paperguard.api import app as A
from paperguard.services.jobs import JobManager


class _Engine:
    info = {"backend": "test"}


@pytest.fixture()
def jobs(tmp_path):
    jm = JobManager(str(tmp_path), _Engine(), {}, refs_cfg={"online": False})
    jid = "20260101-000000-abcdef"
    (jm.root / jid).mkdir()
    with fitz.open() as doc:
        doc.new_page(width=200, height=200).insert_text((20, 40), "hello")
        doc.save(jm.root / jid / "input.pdf")
    jm.jobs[jid] = {"id": jid, "status": "done", "created_at": "2026-01-01T00:00:00", "file_name": "a.pdf"}
    return jm, jid


@pytest.fixture()
def client(jobs, monkeypatch):
    monkeypatch.setitem(A.STATE, "jobs", jobs[0])
    return TestClient(A.app)      # not used as a context manager: the lifespan (model loading) does not run


def test_crop_rejects_path_in_color(client, jobs, tmp_path):
    jm, jid = jobs
    (tmp_path / "secret.png").write_bytes(b"\x89PNG not really")
    r = client.get(f"/api/jobs/{jid}/crop.png", params={"page": 1, "x0": 10, "y0": 10, "x1": 50, "y1": 50,
                                                       "color": "/../../../secret"})
    assert r.status_code == 400


def test_crop_clamps_scale(client, jobs):
    jm, jid = jobs
    r = client.get(f"/api/jobs/{jid}/crop.png", params={"page": 1, "x0": 10, "y0": 10, "x1": 50, "y1": 50,
                                                       "color": "dc2626", "scale": 500})
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    from PIL import Image
    import io
    assert max(Image.open(io.BytesIO(r.content)).size) < 2000


def test_references_worker_survives_a_failing_job(jobs, monkeypatch):
    jm, jid = jobs
    seen, calls = threading.Event(), []

    def flaky(j):
        calls.append(j)
        if len(calls) == 1:
            raise FileNotFoundError("job folder deleted mid-run")
        seen.set()

    monkeypatch.setattr(jm, "_verify_one", flaky)
    jm.ref_q.put("a")
    jm.ref_q.put("b")
    assert seen.wait(5) and calls == ["a", "b"] and jm.ref_worker.is_alive()


def test_delete_refuses_while_references_are_verifying(jobs):
    jm, jid = jobs
    jm._save_refs(jid, {"online": {"status": "running"}, "entries": []})
    assert not jm.delete(jid) and (jm.root / jid).exists()
    jm._save_refs(jid, {"online": {"status": "done"}, "entries": []})
    assert jm.delete(jid) and not (jm.root / jid).exists()
