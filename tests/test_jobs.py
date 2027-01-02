"""End-to-end local service checks using a private, disposable Redis process."""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from io import BytesIO
from zipfile import ZipFile

import pytest
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image
from redis import Redis
from redis.exceptions import RedisError
from rq import SimpleWorker
from rq.serializers import JSONSerializer

from backend.api import main
from backend.jobs.store import Store, digest
from backend.workers.runner import execute

ORIGIN = "https://localhost:8000"
META = {"title": "Tide", "author": "Lee", "language": "en"}


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    exe = os.getenv("MANUPUB_TEST_REDIS") or shutil.which("redis-server")
    if not exe:
        pytest.skip("Set MANUPUB_TEST_REDIS to the Redis server executable")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    temp = tmp_path_factory.mktemp("redis")
    url = f"redis://127.0.0.1:{port}/0"
    proc = subprocess.Popen(
        [
            exe,
            "--bind",
            "127.0.0.1",
            "--port",
            str(port),
            "--save",
            "",
            "--appendonly",
            "no",
        ],
        cwd=temp,
        stdout=subprocess.DEVNULL,
    )
    try:
        for _ in range(50):
            if proc.poll() is not None:
                pytest.fail("Redis startup failed")
            try:
                Redis.from_url(url).ping()
                break
            except RedisError:
                time.sleep(0.1)
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=5)


@pytest.fixture
def client(tmp_path, server, monkeypatch):
    monkeypatch.setenv("MANUPUB_REDIS", server)
    monkeypatch.setenv("MANUPUB_STORAGE", str(tmp_path / "jobs"))
    monkeypatch.setenv("MANUPUB_LOCAL_TOKEN", "local-test")
    monkeypatch.setenv("MANUPUB_ORIGIN", ORIGIN)
    monkeypatch.setattr(main, "store", Store())

    with TestClient(main.app, base_url=ORIGIN) as c:
        c.headers.update(
            {
                "Origin": ORIGIN,
                "X-CSRF-Token": c.get("/api/capabilities").json()["csrfToken"],
            }
        )
        yield c


def prose(path):
    from backend.word import extract

    book = Document()
    for title, line in [
        ("Chapter 1", "Mara watched the tide."),
        ("Chapter 2", "The light came on at dusk."),
    ]:
        book.add_heading(title, level=1)
        book.add_paragraph(line)
        book.add_paragraph("Hold fast.").runs[0].italic = True
    book.save(path)
    return extract(
        path,
        language="en",
        title="The Lantern",
        author="Lee Park",
        publisher="Harbour Press",
    )


def manuscript():
    doc = Document()
    doc.add_heading("Chapter 1", level=1)
    doc.add_paragraph("The tide turned.")
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def upload(c, raw=None, fmt="docx"):
    r = c.post(
        "/api/upload",
        data={"turnstileToken": "local-test", "allowExternalAi": "false"},
        files={"file": ("private." + fmt, raw or manuscript(), main.MIMES[fmt])},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def post(c, url, data, idem="first", status=202):
    r = c.post("/api/" + url, json=data, headers={"Idempotency-Key": idem})
    assert r.status_code == status, r.text
    return r.json()


def run(heavy=False):
    store = main.store
    worker = SimpleWorker(
        [store.queue(heavy)], connection=store.db, serializer=JSONSerializer
    )
    assert worker.work(burst=True, logging_level="ERROR")


def config(key, rev=0):
    return {
        "id": key,
        "revision": rev,
        "mode": "apply_template",
        "template": "fiction-hearth",
        "metadata": META,
        "outputs": ["epub"],
    }


def state(c, key):
    return c.get("/api/jobs/" + key).json()


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_journey(client):
    c = client
    key = upload(c)
    job = "jobs/" + key
    start = {"id": key, "revision": 0}
    first = post(c, "analyze", start)
    assert first == post(c, "analyze", start)
    post(c, "analyze", dict(start, revision=1), status=409)
    assert main.store.queue(False).count == 1
    run()
    assert state(c, key)["state"] == "awaiting_configuration", state(c, key)
    info = c.get("/api/analysis/" + key).json()
    assert info["counts"]["blocks"] == 2
    assert info["confidenceCounts"] == {"high": 1, "medium": 1}
    assert info["wordReview"][0]["confidence"] == "high"
    assert info["wordReview"][1]["excerpt"] == "The tide turned."
    for n, change in enumerate(
        (
            {"wordOverrides": {"missing": "body-paragraph"}},
            {"wordOverrides": {"b2": "unknown-role"}},
            {
                "wordOverrides": {"b2": "quote"},
                "mode": "preserve_formatting",
                "template": None,
            },
        )
    ):
        post(c, "convert", dict(config(key), **change), f"bad-review-{n}", 422)
    cfg = config(key)
    assert c.get("/api/capabilities").json()["outputs"] == ["epub"]
    post(c, "convert", dict(cfg, outputs=["kfx"]), "bad", 422)
    buf = BytesIO()
    Image.new("RGB", (120, 160), "red").save(buf, "PNG")
    r = c.post(
        "/api/cover/" + key,
        files={"file": ("image.png", buf.getvalue(), "image/png")},
        data={"revision": 0},
    )
    assert r.status_code == 201, r.text
    cfg.update(coverId=r.json()["coverId"], wordOverrides={"b2": "quote"})
    draft = c.get("/api/preview/" + key + "?draft=true")
    assert draft.status_code == 200 and "The tide turned." in draft.text
    assert 'data-design="fantasy-atlas"' in draft.text
    assert "sandbox" in draft.headers["content-security-policy"]
    with TestClient(main.app, base_url=ORIGIN) as other:
        assert other.get("/api/preview/" + key + "?draft=true").status_code == 404
    post(c, "convert", cfg, "build")
    assert c.get("/api/preview/" + key + "?draft=true").status_code == 409
    run()
    ready = state(c, key)
    assert ready["state"] == "ready", ready
    assert ready["revision"] == 1
    assert c.get("/api/preview/" + key).status_code == 404
    events = c.get("/api/" + job + "/events", headers={"Last-Event-ID": "2"})
    snapshots = [
        json.loads(line[6:])
        for line in events.text.splitlines()
        if line.startswith("data: ")
    ]
    assert [s["sequence"] for s in snapshots] == list(range(3, ready["sequence"] + 1))
    assert [s["state"] for s in snapshots] == [
        "extracting",
        "analyzing",
        "awaiting_configuration",
        "formatting",
        "generating",
        "validating_epub",
        "quality_checking",
        "ready",
    ]

    def download(kind):
        ticket = post(c, job + "/ticket", {"revision": 1, "kind": kind}, status=200)
        headers = {"Authorization": "Bearer " + ticket["token"]}
        url = "/api/download/" + key + "?kind=" + kind
        assert c.get(url).status_code == 404
        res = c.get(url, headers=headers)
        assert res.status_code == 200 and "no-store" in res.headers["cache-control"]
        return res.content, headers

    before = main.store.load(key)
    assert 0 < before["deadline"] - time.time() <= 60
    assert c.get("/api/capabilities").json()["currentJob"]["state"] == "ready"
    assert main.store.load(key)["deadline"] == before["deadline"]
    source = c.get("/api/preview/" + key + "?source=true").json()
    assert source["coverPage"] is True
    report, _ = download("report")
    assert json.loads(report)["wordOverrides"] == {"b2": "quote"}
    assert json.loads(report)["elementCounts"]["quote"] == 1
    assert b"The tide turned." not in report
    assert c.get("/api/analysis/" + key).json()["lastConfig"]["wordOverrides"] == {
        "b2": "quote"
    }
    post(c, "convert", cfg, "stale", 409)
    post(c, "convert", dict(cfg, revision=1, template="fiction-side-a"), "adjust", 409)
    url = "/api/download/" + key + "?kind=epub"
    ticket = post(c, job + "/ticket", {"revision": 1, "kind": "epub"}, status=200)
    extra = {"Authorization": "Bearer " + ticket["token"]}
    with TestClient(main.app, base_url=ORIGIN) as other:
        assert other.get(url, headers=extra).status_code == 404
        assert other.get("/api/jobs/" + key).status_code == 404
    data, auth = download("epub")
    assert json.loads(report)["sha256"] == digest(data)
    with ZipFile(BytesIO(data)) as z:
        assert "EPUB/cover.xhtml" in z.namelist()
    assert not (main.store.root / key).exists()
    assert c.get("/api/capabilities").json()["currentJob"] is None
    assert c.get(url, headers=auth).status_code == 410
    assert c.get(url, headers=extra).status_code == 410
    for path in ("analysis/", "preview/"):
        assert c.get("/api/" + path + key).status_code == 410
    marker = main.store.load(key)
    assert not marker["tickets"] and "config" not in marker
    for _ in range(2):
        assert c.delete("/api/session/" + key).status_code == 204
    assert not (main.store.root / key).exists()
    assert c.get("/api/jobs/" + key).status_code == 410


def test_unsupported_manuscripts(client):
    assert set(client.get("/api/capabilities").json()["inputs"]) == {
        "doc",
        "docx",
        "pdf",
        "epub",
    }
    for name, mime in (
        ("book.idml", "application/vnd.adobe.indesign-idml-package"),
        ("book.indd", "application/octet-stream"),
    ):
        response = client.post(
            "/api/upload",
            files={"file": (name, b"PK\x03\x04sample", mime)},
            data={"turnstileToken": "local-test", "allowExternalAi": "false"},
        )
        assert response.status_code == 415


def test_admission_and_cancelled_cleanup(client):
    c = client
    assert (
        c.post("/api/upload", headers={"Origin": "https://other.example"}).status_code
        == 403
    )
    assert (
        c.post(
            "/api/upload",
            files={"file": ("book.pdf", b"abc", "application/pdf")},
            data={"turnstileToken": "local-test", "allowExternalAi": "false"},
        ).status_code
        == 415
    )
    key = upload(c)
    data = {"id": key, "revision": 0}
    assert c.post("/api/analyze", json=data).status_code == 422
    post(c, "analyze", data)
    previous = main.store.load(key)
    route = f"jobs/{key}/"
    post(c, route + "cancel", {"revision": 0})
    assert main.store.queue(False).count == 0
    assert state(c, key)["state"] == "cancelled"
    assert not (main.store.root / key).exists()
    execute(key, 0, previous["task"])
    assert state(c, key)["state"] == "cancelled"
    assert c.get("/api/capabilities").json()["currentJob"] is None
    assert upload(c) != key


def test_uncollected_result_expires_even_if_reopened(client):
    key = upload(client)
    store = main.store
    record = store.load(key)
    record.update(state="ready", deadline=time.time() + 10)
    store.save(record)
    assert client.get("/api/capabilities").json()["currentJob"]["state"] == "ready"
    assert store.load(key)["deadline"] == record["deadline"]
    record["deadline"] = time.time() - 1
    store.db.set("mp:job:" + key, json.dumps(record))
    store.sweep()
    assert not (store.root / key).exists()
    assert client.get("/api/capabilities").json()["currentJob"] is None


def test_recovery_and_orphan_cleanup(client):
    c = client
    key = upload(c)
    post(c, "analyze", {"id": key, "revision": 0})
    s = main.store
    j = s.load(key)
    s.queue(False).remove(j["task"])
    j["queued"] = time.time() - 90
    s.save(j)
    Store().sweep()
    assert s.queue(False).count == 1 and s.load(key)["task"] != j["task"]
    run()
    assert state(c, key)["state"] == "awaiting_configuration"
    s.db.delete("mp:job:" + key)
    Store().sweep()
    assert not (s.root / key).exists()


@pytest.mark.parametrize("reason", ["cancel", "restart", "expiry"])
@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_active_interruption(client, reason):
    import psutil

    c = client
    key = upload(c)
    post(c, "analyze", {"id": key, "revision": 0})
    run()
    post(c, "convert", config(key), "build")
    s = main.store
    worker = subprocess.Popen(
        [sys.executable, "-m", "backend.workers.runner", "standard"],
        stdout=subprocess.DEVNULL,
    )
    try:
        for _ in range(200):
            job = s.load(key)
            if job["state"] == "validating_epub" and job.get("process"):
                break
            time.sleep(0.05)
        assert job["state"] == "validating_epub", job["state"]
        proc = psutil.Process(job["process"][0])
        assert proc.is_running()
        if reason == "cancel":
            post(c, f"jobs/{key}/cancel", {"revision": 1})
            assert state(c, key)["state"] == "cancelled"
        else:
            worker.kill()
            worker.wait(timeout=5)
            job = s.load(key)
            if reason == "restart":
                job["heartbeat"] = time.time() - 60
            else:
                job["deadline"] = time.time() - 1
            s.db.set("mp:job:" + key, json.dumps(job))
            Store().sweep()
            if reason == "expiry":
                assert c.get("/api/jobs/" + key).status_code == 410
                assert not (s.root / key).exists()
            else:
                assert state(c, key)["error"]["code"] == "worker_lost"
        assert not proc.is_running()
        assert not (s.root / key / job["lease"]).exists()
        execute(key, 1, job["task"])
        assert not s.load(key)["artifacts"]
    finally:
        if worker.poll() is None:
            worker.terminate()
            worker.wait(timeout=5)
    assert not (s.root / key).exists()


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
@pytest.mark.parametrize("view,split", [("single", [2, 3]), ("spreads", [])])
def test_double_pages_job(client, tmp_path, view, split):
    from reportlab.pdfgen.canvas import Canvas

    path = tmp_path / "spreads.pdf"
    c = Canvas(str(path), pagesize=(840, 560))
    for n in (1, 2, 3):
        c.drawString(60, 400, f"Left words {n}")
        c.drawString(480, 400, f"Right words {n}")
        c.showPage()
    c.save()
    key = upload(client, path.read_bytes(), "pdf")
    post(client, "analyze", {"id": key, "revision": 0})
    run(True)
    cfg = dict(config(key), mode="preserve_layout", template=None, pageView=view)
    post(client, "convert", cfg, "split")
    run(True)
    assert state(client, key)["state"] == "ready", state(client, key)
    job = main.store.load(key)
    folder = main.store.root / key / job["published"]
    report = json.loads((folder / "report.json").read_text(encoding="utf8"))
    assert report["options"]["pageView"] == view
    assert report["advancedLayout"]["splitPages"] == split


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_advanced_fixed_job(client, tmp_path):
    from examples.pdf_samples import canvas

    path = tmp_path / "panels.pdf"
    c = canvas(path)
    for left in (10, 220):
        c.setFillColorRGB(0.2, 0.4, 0.5)
        c.rect(left, 30, 190, 500, stroke=0, fill=1)
    c.setFillColorRGB(1, 1, 1)
    c.drawString(40, 470, "A long journey home")
    c.save()
    key = upload(client, path.read_bytes(), "pdf")
    post(client, "analyze", {"id": key, "revision": 0})
    run(True)
    assert state(client, key)["state"] == "awaiting_configuration"
    plan = client.get("/api/analysis/" + key).json()["fixedPlan"]
    assert plan["engine"] == "advanced"
    assert plan["layerPages"] == plan["panelPages"] == [1]
    cfg = dict(config(key), mode="preserve_layout", template=None)
    post(client, "convert", dict(cfg, advancedFixed={"spread": "rtl"}), "invalid", 422)
    # This PDF has no double pages, so there is no view to choose.
    post(client, "convert", dict(cfg, pageView="spreads"), "view", 422)
    post(client, "convert", cfg, "advanced")
    run(True)
    assert state(client, key)["state"] == "ready", state(client, key)
    job = main.store.load(key)
    folder = main.store.root / key / job["published"]
    report = json.loads((folder / "report.json").read_text(encoding="utf8"))
    assert report["advancedLayout"]["panelCount"] == 2
    assert report["advancedLayout"]["liveTextPages"] == 1
    assert report["fixedEngine"] == "advanced"
    assert "advancedFixed" not in report["options"]
    ticket = post(
        client, f"jobs/{key}/ticket", {"revision": 1, "kind": "epub"}, status=200
    )
    downloaded = client.get(
        f"/api/download/{key}?kind=epub",
        headers={"Authorization": "Bearer " + ticket["token"]},
    )
    assert (
        downloaded.status_code == 200 and digest(downloaded.content) == report["sha256"]
    )
    with ZipFile(BytesIO(downloaded.content)) as z:
        assert b"A long journey home" in z.read("EPUB/page-1.xhtml")


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
@pytest.mark.parametrize("fmt", ["pdf", "doc", "epub"])
def test_routes(client, fmt, tmp_path):
    from pathlib import Path

    from backend.epub import build
    from examples.pdf_samples import generate

    if fmt == "pdf":
        generate(tmp_path)
        raw = (tmp_path / "illustrated.pdf").read_bytes()
    if fmt == "doc":
        if not Path(".tools/poi").exists():
            pytest.skip("POI required")
        raw = Path("tests/fixtures/styled.doc").read_bytes()
    if fmt == "epub":
        build(prose(tmp_path / "book.docx"), "fiction-hearth", tmp_path / "book.epub")
        buf = BytesIO()
        with ZipFile(tmp_path / "book.epub") as src, ZipFile(buf, "w") as out:
            for name in src.namelist():
                if name != "mimetype":
                    out.writestr(name, src.read(name))
        raw = buf.getvalue()
    key = upload(client, raw, fmt)
    post(client, "analyze", {"id": key, "revision": 0})
    run(fmt == "pdf")
    assert state(client, key)["state"] == "awaiting_configuration", state(client, key)
    info = client.get("/api/analysis/" + key).json()
    cfg = config(key)
    if fmt == "pdf":
        cfg.update(mode="preserve_layout", template=None)
    if fmt == "epub":
        cfg.update(
            mode="preserve_formatting", template=None, toc="preserve", metadata=None
        )
    assert not info["reviewItems"]
    post(client, "convert", cfg, "build")
    run(fmt == "pdf")
    assert state(client, key)["state"] == "ready", state(client, key)
    if fmt == "epub":
        assert "repairing" in [s["state"] for s in main.store.load(key)["events"]]


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_epub_accepts_a_template(client, tmp_path):
    from backend.epub import build

    build(prose(tmp_path / "book.docx"), "fiction-hearth", tmp_path / "book.epub")
    key = upload(client, (tmp_path / "book.epub").read_bytes(), "epub")
    post(client, "analyze", {"id": key, "revision": 0})
    run()
    info = client.get("/api/analysis/" + key).json()
    assert info["modes"] == ["preserve_formatting", "apply_template"], info["warnings"]
    cfg = dict(config(key), template="fiction-side-a", toc="preserve")
    post(client, "convert", dict(cfg, metadata=None), "bare", 422)
    keep = dict(cfg, mode="preserve_formatting", template=None)
    post(client, "convert", keep, "extra", 422)
    post(client, "convert", cfg, "restyle")
    run()
    assert state(client, key)["state"] == "ready", state(client, key)
    source = client.get("/api/preview/" + key + "?source=true").json()
    assert "Mara watched" in "".join(source["sections"])
    opened(client, key)
    key, _ = analyzed(client, (tmp_path / "book.epub").read_bytes(), "epub")
    post(client, "convert", dict(keep, id=key, metadata=None), "repair")
    run()
    assert state(client, key)["state"] == "ready", state(client, key)
    url = "/api/preview/" + key + "?source=true"
    assert client.get(url).status_code == 404


def test_invalid_archive_and_expired_access(client):
    key = upload(client, b"PK\x03\x04bad")
    post(client, "analyze", {"id": key, "revision": 0})
    run()
    j = state(client, key)
    assert j["state"] == "failed" and not j["error"]["retryable"]
    assert not (main.store.root / key / "source.docx").exists()
    assert not (main.store.root / key).exists()
    s = main.store
    record = s.load(key)
    record["deadline"] = time.time() - 1
    s.db.set("mp:job:" + key, json.dumps(record))
    assert client.get("/api/jobs/" + key).status_code == 410
    s.sweep()
    assert not (s.root / key).exists()


def test_live_events_and_checkpoint(client):
    from concurrent.futures import ThreadPoolExecutor

    key = upload(client)
    post(client, "analyze", {"id": key, "revision": 0})
    with ThreadPoolExecutor() as pool:
        stream = pool.submit(
            client.get, f"/api/jobs/{key}/events", headers={"Last-Event-ID": "1"}
        )
        time.sleep(0.2)
        assert not stream.done()
        run()
        response = stream.result(timeout=5)
    assert response.headers["content-type"].startswith("text/event-stream")
    assert [line for line in response.text.splitlines() if line.startswith("id: ")] == [
        "id: 2",
        "id: 3",
        "id: 4",
        "id: 5",
    ]
    record = main.store.load(key)
    (main.store.root / key / record["baseline"] / "book.json").write_bytes(b"changed")
    post(client, "convert", config(key), "changed", 409)
    assert state(client, key)["state"] == "awaiting_configuration"


def test_preview_strips_active_content(tmp_path):
    from backend.epub import build
    from backend.workers.engine import preview

    src = tmp_path / "book.epub"
    dest = tmp_path / "unsafe.epub"
    build(prose(tmp_path / "test.docx"), "fiction-side-a", src)
    with ZipFile(src) as original, ZipFile(dest, "w") as copy:
        for name in original.namelist():
            raw = original.read(name)
            if name.endswith(".xhtml"):
                raw = raw.replace(
                    b"<body>",
                    b'<body><script>secret()</script><a href="https://example.org" onclick="bad()">Label</a><iframe src="https://example.org"/><style>bad()</style>',
                )
            copy.writestr(name, raw)
    html = preview(dest)
    assert "Label" in html and "Mara watched" in html
    assert all(
        term not in html
        for term in ("secret", "example.org", "onclick", "bad()", "iframe", "<script")
    )


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_review_resubmit(client, tmp_path):
    from backend.epub import build

    src = tmp_path / "book.epub"
    build(prose(tmp_path / "test.docx"), "fiction-hearth", src)
    stream = BytesIO()
    with ZipFile(src) as original, ZipFile(stream, "w") as copy:
        for name in original.namelist():
            if name != "mimetype":
                copy.writestr(name, original.read(name))
    key = upload(client, stream.getvalue(), "epub")
    post(client, "analyze", {"id": key, "revision": 0})
    run()
    cfg = {
        "id": key,
        "revision": 0,
        "toc": "preserve",
        "mode": "preserve_formatting",
        "outputs": ["epub"],
        "autoRepair": False,
    }
    post(client, "convert", cfg, "build")
    run()
    assert state(client, key)["state"] == "awaiting_configuration"
    assert (
        client.get("/api/analysis/" + key).json()["reviewItems"][0]["issueId"]
        == "epub_review"
    )
    cfg.update(revision=1, autoRepair=True)
    post(client, "convert", cfg, "unresolved", 422)
    cfg["decisions"] = [{"issueId": "epub_review", "optionId": "recheck"}]
    post(client, "convert", cfg, "approved")
    run()
    assert state(client, key)["state"] == "ready"


@pytest.mark.parametrize(
    "entry",
    [
        "../path",
        "C:/file",
        "a\\b",
        "a/./b",
        "deep/" * 21 + "a",
        "link",
        "nested",
        "collision",
        "ratio",
    ],
)
def test_archive_guards(entry):
    from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

    from backend.packages import inspect_package

    buf = BytesIO()
    with ZipFile(buf, "w", compression=ZIP_DEFLATED) as z:
        if entry == "link":
            link = ZipInfo("link")
            link.external_attr = 0o120777 << 16
            z.writestr(link, "target")
        elif entry == "nested":
            z.writestr("asset", b"PK\x03\x04")
        elif entry == "collision":
            z.writestr("File", "a")
            z.writestr("file", "b")
        else:
            z.writestr(entry, b"A" * (200000 if entry == "ratio" else 1))
    if entry == r"a\b":
        # Windows normalizes separators when writing a ZIP.
        buf = BytesIO(buf.getvalue().replace(b"a/b", rb"a\b"))
    with ZipFile(buf) as z, pytest.raises(ValueError):
        inspect_package(z)


def test_session_slot_survives_missing_job_cookie(client):
    def send():
        return client.post(
            "/api/upload",
            files={"file": ("book.docx", manuscript(), main.MIMES["docx"])},
            data={"turnstileToken": "local-test", "allowExternalAi": "false"},
        )

    key = upload(client)
    client.cookies.delete("mp_job")
    assert send().status_code == 429
    assert (main.store.root / key).exists()
    # Nobody can reach a book without its secret, so a new upload replaces it.
    client.cookies.delete("mp_session")
    assert send().status_code == 201
    assert not (main.store.root / key).exists()
    assert len(list(main.store.root.iterdir())) == 1


def test_shorter_retention_caps_old_deadlines_once(client):
    key = upload(client)
    s = main.store
    record = s.load(key)
    record["deadline"] = time.time() + 400 * 86400
    s.save(record)
    s.sweep()
    deadline = s.load(key)["deadline"]
    assert 55 < deadline - time.time() <= 60
    s.sweep()
    assert s.load(key)["deadline"] == deadline


def test_only_open_drafts_renew(client):
    key, _ = analyzed(client, manuscript(), "docx")
    s = main.store
    record = s.load(key)
    assert 590 < record["deadline"] - time.time() <= 600
    record["deadline"] = time.time() + 60
    s.db.set("mp:job:" + key, json.dumps(record))
    response = client.get("/api/capabilities")
    assert response.json()["currentJob"]["id"] == key
    assert response.json()["draftIdleSeconds"] == 600
    assert 590 < s.load(key)["deadline"] - time.time() <= 600
    cookies = response.headers.get_list("set-cookie")
    for name in ("mp_session", "mp_job", "mp_csrf"):
        assert any(c.startswith(name + "=") and "Max-Age=1200" in c for c in cookies)
    s.sweep()
    assert (s.root / key).exists()
    assert client.delete("/api/session/" + key).status_code == 204
    assert not (s.root / key).exists()
    assert 0 < s.db.ttl("mp:job:" + key) <= 600


def test_queue_limit_includes_both_queues(client, monkeypatch):
    from backend.jobs import store

    monkeypatch.setattr(store, "QUEUE_LIMIT", 1)
    key = upload(client)
    queue = main.store.queue(True)
    task = queue.enqueue_call(
        "backend.workers.runner.execute", args=("test", 0, "dummy")
    )
    try:
        post(client, "analyze", {"id": key, "revision": 0}, status=429)
        assert state(client, key)["state"] == "uploaded"
    finally:
        queue.remove(task.id)
        task.delete()


def test_purge_retries_when_windows_file_busy(client, monkeypatch):
    key = upload(client)
    folder = main.store.root / key
    with monkeypatch.context() as patch:

        def locked(path, **kwargs):
            (path / ".manupub").unlink()
            raise PermissionError()

        patch.setattr(shutil, "rmtree", locked)
        assert client.delete("/api/session/" + key).status_code == 204
        assert client.get("/api/jobs/" + key).status_code == 410
        assert main.store.db.get("mp:overdue")
    main.store.sweep()
    assert not folder.exists()


def test_staging_fail_closed(client, monkeypatch):
    monkeypatch.setenv("MANUPUB_PROFILE", "staging")
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 503
    assert client.get("/api/capabilities").status_code == 403
    monkeypatch.delenv("MANUPUB_LOCAL_TOKEN")
    for name, value in [
        ("TURNSTILE_SECRET", "test"),
        ("TURNSTILE_SITE_KEY", "public"),
        ("MANUPUB_PROXY", "testclient"),
    ]:
        monkeypatch.setenv(name, value)
    assert client.get("/api/capabilities").status_code == 403
    client.headers["X-Manupub-IP"] = "192.0.2.1"
    assert client.get("/api/capabilities").json()["browserToken"] is None
    assert client.post("/api/analyze", json={}).status_code == 503
    for key in ["mp:standard", "mp:cleanup"]:
        main.store.db.set(key, "ok", ex=10)
    main.store.db.delete("mp:overdue")
    assert client.get("/health/ready").status_code == 200
    monkeypatch.setenv("MANUPUB_MIN_FREE", str(10**18))
    assert client.get("/health/ready").status_code == 503


def test_production_admission(client, monkeypatch):
    monkeypatch.setenv("MANUPUB_PROFILE", "production")
    monkeypatch.delenv("MANUPUB_LOCAL_TOKEN")
    for name, value in [
        ("TURNSTILE_SECRET", "test"),
        ("TURNSTILE_SITE_KEY", "public"),
        ("MANUPUB_PROXY", "testclient"),
    ]:
        monkeypatch.setenv(name, value)
    client.headers["X-Manupub-IP"] = "192.0.2.1"
    assert client.get("/api/capabilities").status_code == 403
    client.headers["CF-Connecting-IP"] = "192.0.2.1"
    caps = client.get("/api/capabilities").json()
    assert caps["admission"] == "turnstile" and not caps["testing"]
    assert "pdf" not in caps["inputs"]
    main.store.db.set("mp:heavy", "ok", ex=10)
    assert "pdf" in client.get("/api/capabilities").json()["inputs"]


@pytest.mark.parametrize(
    "result,status",
    [
        ({"success": True, "hostname": "wrong", "action": "upload"}, 403),
        ({"success": True, "hostname": "localhost", "action": "other"}, 403),
        ({"success": False}, 403),
        (None, 503),
    ],
)
def test_siteverify_fails_closed(result, status, monkeypatch):
    from backend.api import admission
    from backend.jobs.store import Problem

    monkeypatch.setenv("TURNSTILE_SECRET", "fixture")
    monkeypatch.setenv("MANUPUB_ORIGIN", ORIGIN)

    def reply(request, timeout):
        assert (
            request.full_url
            == "https://challenges.cloudflare.com/turnstile/v0/siteverify"
        )
        if result is None:
            raise TimeoutError()
        return BytesIO(json.dumps(result).encode())

    monkeypatch.setattr(admission, "urlopen", reply)
    with pytest.raises(Problem) as error:
        admission.verify("test", "192.0.2.1")
    assert error.value.status == status


def analyzed(c, raw, fmt, **options):
    key = upload(c, raw, fmt)
    post(c, "analyze", {"id": key, "revision": 0, **options})
    run(fmt == "pdf")
    return key, state(c, key)


def opened(c, key):
    """Download the current EPUB and return its response and joined page text."""
    revision = state(c, key)["revision"]
    ticket = post(
        c, f"jobs/{key}/ticket", {"revision": revision, "kind": "epub"}, status=200
    )
    res = c.get(
        f"/api/download/{key}?kind=epub",
        headers={"Authorization": "Bearer " + ticket["token"]},
    )
    assert res.status_code == 200
    with ZipFile(BytesIO(res.content)) as z:
        pages = [n for n in z.namelist() if n.endswith(".xhtml")]
        return res, " ".join(z.read(n).decode() for n in pages)


@pytest.mark.parametrize(
    "fmt,code",
    [("pdf", "pdf_locked"), ("docx", "word_damaged"), ("pdf", "pdf_damaged")],
)
def test_refusal_explains_the_cause(client, tmp_path, fmt, code):
    from pypdf import PdfWriter

    from backend.reasons import MESSAGES

    if code == "pdf_locked":
        writer = PdfWriter()
        writer.add_blank_page(300, 400)
        writer.encrypt("synthetic")
        buf = BytesIO()
        writer.write(buf)
        raw = buf.getvalue()
    elif fmt == "pdf":
        raw = b"%PDF-1.7\nprivate words"
    else:
        buf = BytesIO()
        with ZipFile(BytesIO(manuscript())) as src, ZipFile(buf, "w") as out:
            for name in src.namelist():
                data = src.read(name)
                out.writestr(name, data[:80] if name == "word/document.xml" else data)
        raw = buf.getvalue()
    key, snapshot = analyzed(client, raw, fmt)
    assert snapshot["state"] == "failed"
    assert snapshot["error"]["message"] == MESSAGES[code]
    assert snapshot["error"]["stage"] in ("validating", "extracting")
    assert not (main.store.root / key).exists()


def headed_pdf(path):
    from examples.pdf_samples import canvas

    c = canvas(path)
    for i, word in enumerate(["harbour", "lantern", "bridge", "garden", "tower"]):
        c.setFont("Helvetica", 8)
        c.drawString(35, 535, "THE LONG TIDE")
        c.drawString(200, 20, str(i + 1))
        c.setFont("Helvetica", 12)
        c.drawString(35, 480, f"Mara walked to the {word} and waited there.")
        c.showPage()
    c.save()
    return path.read_bytes()


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_pdf_complex_pages_download(client, tmp_path):
    from examples.pdf_samples import canvas

    path = tmp_path / "mixed.pdf"
    c = canvas(path)
    for i in range(4):
        c.drawString(20, 400, f"left {i}")
        c.drawString(270, 400, "right")
        c.showPage()
    c.drawString(35, 400, "The last page can flow.")
    c.save()
    key, _ = analyzed(client, path.read_bytes(), "pdf")
    info = client.get("/api/analysis/" + key).json()
    assert not info["reviewItems"] and "apply_template" in info["modes"]
    assert info["imagePages"] == [1, 2, 3, 4]
    post(client, "convert", config(key), "mixed")
    run(True)
    assert state(client, key)["state"] == "ready", state(client, key)
    _, text = opened(client, key)
    assert text.count('class="page-image"') == 4
    assert (
        text.index("Page 1 of the original")
        < text.index("Page 4 of the original")
        < text.index("The last page can flow.")
    )


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_pdf_chapter_review(client, tmp_path):
    from examples.pdf_samples import canvas

    path = tmp_path / "chapters.pdf"
    c = canvas(path)
    for n, title in enumerate(["The Harbour", "The Return", "Morning Light"]):
        c.setFont("Helvetica", 9)
        c.drawString(35, 535, "AN OLD STORY")
        c.setFont("Helvetica-Bold", 13)
        c.drawString(35, 460, title)
        c.setFont("Helvetica", 12)
        c.drawString(35, 425, "The tide was falling and the waiting was over.")
        c.showPage()
    c.save()
    key, _ = analyzed(client, path.read_bytes(), "pdf")
    info = client.get("/api/analysis/" + key).json()
    assert info["elementCounts"]["body-paragraph"] >= 3
    assert "scoreBasis" not in info
    assert info["pdfFindings"][0]["code"] == "chapter_review"
    rows = info["chapters"]["apply_template"]
    assert rows == info["chapters"]["preserve_formatting"]
    assert [r["label"] for r in rows] == ["The Harbour", "The Return", "Morning Light"]
    assert all(r.get("reviewReason") and not r["detected"] for r in rows)
    first, second, _ = rows
    for revision, remove in enumerate([False, True]):
        if revision:
            key, _ = analyzed(client, path.read_bytes(), "pdf")
        cfg = dict(
            config(key),
            removeRunning=remove,
            chapters={first["id"]: True, second["id"]: True},
            chapterNames={first["id"]: "New Harbour"},
        )
        if revision:
            cfg.update(mode="preserve_formatting", template=None)
        post(client, "convert", cfg, str(revision))
        run(True)
        assert state(client, key)["state"] == "ready", state(client, key)
        res, text = opened(client, key)
        with ZipFile(BytesIO(res.content)) as z:
            nav = z.read("EPUB/nav.xhtml").decode()
        assert "New Harbour" in nav and "The Return" in nav
        assert "Morning Light" not in nav
        assert text.count("AN OLD STORY") == (0 if remove else 3)
        assert all(row["label"] in text for row in rows)


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_running_headers_and_language(client, tmp_path):
    c = client
    key, snapshot = analyzed(c, headed_pdf(tmp_path / "book.pdf"), "pdf", language="fr")
    assert snapshot["state"] == "awaiting_configuration", snapshot
    info = c.get("/api/analysis/" + key).json()
    assert info["metadata"]["language"] == "fr"
    assert info["runningMatter"]["pages"] == 5
    assert info["runningMatter"]["example"] == "THE LONG TIDE"
    cfg = dict(config(key), removeRunning=True)
    post(c, "convert", dict(cfg, mode="preserve_layout", template=None), "bad", 422)
    post(c, "convert", dict(cfg, chapters={"missing": True}), "worse", 422)
    post(c, "convert", cfg, "trimmed")
    run(True)
    assert state(c, key)["state"] == "ready", state(c, key)
    source = c.get(f"/api/preview/{key}?source=true").json()["sections"]
    assert "LONG TIDE" not in " ".join(source)
    _, text = opened(c, key)
    assert "LONG TIDE" not in text and "to the lantern and" in text
    key, _ = analyzed(c, (tmp_path / "book.pdf").read_bytes(), "pdf", language="fr")
    post(c, "convert", dict(cfg, id=key, removeRunning=False), "kept")
    run(True)
    assert state(c, key)["state"] == "ready", state(c, key)
    assert opened(c, key)[1].count("LONG TIDE") == 5


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
@pytest.mark.parametrize("mode", ["apply_template", "preserve_formatting"])
def test_chapter_choices_and_file_name(client, mode):
    c = client
    doc = Document()
    doc.add_heading("Chapter 1", level=1)
    doc.add_paragraph("The tide turned.")
    doc.add_paragraph().add_run("The Lamp Room").bold = True
    doc.add_paragraph("A bell rang.")
    buf = BytesIO()
    doc.save(buf)
    key, _ = analyzed(c, buf.getvalue(), "docx")
    rows = c.get("/api/analysis/" + key).json()["chapters"][mode]
    assert [(r["label"], r["detected"]) for r in rows] == [
        ("Chapter 1", True),
        ("The Lamp Room", False),
    ]
    cfg = dict(
        config(key),
        mode=mode,
        template="fiction-hearth" if mode == "apply_template" else None,
        chapters={rows[1]["id"]: True},
        chapterNames={rows[0]["id"]: "Low Water"},
        metadata=dict(META, title="Tide: L\u2019\u00e9t\u00e9?"),
    )
    post(c, "convert", dict(cfg, removeRunning=True), "bad", 422)
    for i, names in enumerate(({"missing": "A"}, {rows[0]["id"]: "A\x01B"})):
        post(c, "convert", dict(cfg, chapterNames=names), f"name{i}", 422)
    post(c, "convert", cfg, "build")
    run()
    assert state(c, key)["state"] == "ready", state(c, key)
    res, text = opened(c, key)
    with ZipFile(BytesIO(res.content)) as z:
        nav = z.read("EPUB/nav.xhtml").decode()
    assert "The Lamp Room" in nav
    assert "Low Water" in nav and "Chapter 1" not in nav and "Chapter 1" in text
    assert res.headers["content-disposition"].endswith(
        "filename*=UTF-8''Tide%20L%E2%80%99%C3%A9t%C3%A9.epub"
    )


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_word_chapter_recommendations(client):
    doc = Document()
    doc.add_paragraph("Contents")
    doc.add_paragraph("low water .... 1")
    doc.add_paragraph("high water .... 2")
    for name in ("low water", "high water"):
        doc.add_paragraph(name).paragraph_format.page_break_before = True
        doc.add_paragraph("The sun was setting as we left the old harbour. " * 8)
    buf = BytesIO()
    doc.save(buf)
    key, _ = analyzed(client, buf.getvalue(), "docx")
    info = client.get("/api/analysis/" + key).json()
    assert info["scoreBasis"] == "synthetic-word-v1"
    issue = next(f for f in info["wordFindings"] if f["code"] == "chapter_review")
    assert issue["count"] == 2
    assert any(w["message"] == issue["message"] for w in info["warnings"])
    rows = [r for r in info["chapters"]["apply_template"] if r.get("reviewReason")]
    assert [(r["label"], r["detected"]) for r in rows] == [
        ("low water", False),
        ("high water", False),
    ]
    target = rows[0]["id"]
    review = next(r for r in info["wordReview"] if r["id"] == target)
    assert review["candidate"]["action"] == "suggest"
    assert 0.70 <= review["candidate"]["patternScore"] < 0.85
    cfg = dict(config(key), chapters={target: True}, chapterNames={target: "Low Tide"})
    post(client, "convert", cfg, "review")
    run()
    assert state(client, key)["state"] == "ready", state(client, key)
    res, text = opened(client, key)
    with ZipFile(BytesIO(res.content)) as z:
        nav = z.read("EPUB/nav.xhtml").decode()
    assert "Low Tide" in nav and "high water" not in nav
    assert "low water" in text and "high water" in text


def test_failed_conversion_purges_settings(client):
    from backend.reasons import MESSAGES

    c = client
    key, _ = analyzed(c, manuscript(), "docx")
    post(c, "convert", config(key), "build")
    model = main.store.root / key / main.store.load(key)["baseline"] / "book.json"
    original = model.read_bytes()
    model.write_bytes(original + b" ")
    run()
    snapshot = state(c, key)
    assert snapshot["state"] == "failed", snapshot
    assert snapshot["error"]["message"] == MESSAGES["content_check"]
    assert not (main.store.root / key).exists()
    assert "config" not in main.store.load(key)
    assert c.get("/api/analysis/" + key).status_code == 409
    assert c.get("/api/capabilities").json()["currentJob"] is None


def test_cancelled_conversion_purges_settings(client):
    c = client
    key, _ = analyzed(c, manuscript(), "docx")
    queued = post(c, "convert", config(key), "build")
    post(c, f"jobs/{key}/cancel", {"revision": queued["revision"]}, "stop")
    assert state(c, key)["state"] == "cancelled"
    assert not (main.store.root / key).exists()
    assert "config" not in main.store.load(key)
    post(c, "convert", config(key, queued["revision"]), "second", 409)


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_google_font_choices(client):
    c = client
    sample = c.get("/api/fonts/lora.ttf")
    assert sample.headers["content-type"] == "font/ttf"
    assert sample.headers["access-control-allow-origin"] == "*"
    assert "public" in sample.headers["cache-control"]
    assert c.get("/api/fonts/missing").status_code == 422
    key, _ = analyzed(c, manuscript(), "docx")
    cfg = dict(config(key), fonts={"headings": "cinzel", "body": "lora"})
    for i, wrong in enumerate(
        (
            {"fonts": {"body": "cinzel"}},
            {"fonts": {"footer": "lora"}},
            {"mode": "preserve_formatting", "template": None},
        )
    ):
        post(c, "convert", dict(cfg, **wrong), f"bad{i}", 422)
    post(c, "convert", cfg, "fonts")
    run()
    assert state(c, key)["state"] == "ready", state(c, key)
    saved = c.get("/api/analysis/" + key).json()["lastConfig"]["fonts"]
    assert saved["body"] == "lora" and saved["title"] is None
    res, _ = opened(c, key)
    with ZipFile(BytesIO(res.content)) as z:
        names = {n for n in z.namelist() if n.startswith("EPUB/fonts/")}
    assert names == {
        f"EPUB/fonts/{n}.ttf"
        for n in (
            *("cinzel", "cinzel-bold", "lora"),
            *("lora-bold", "lora-italic", "lora-bold-italic"),
        )
    }


def test_restored_page_options(tmp_path, monkeypatch):
    key = "a" * 48
    monkeypatch.setattr(main.store, "root", tmp_path)
    folder = tmp_path / key / "baseline"
    folder.mkdir(parents=True)
    saved = folder / "analysis.json"
    info = {
        "modes": ["apply_template"],
        "templates": ["fiction-hearth"],
        "pages": ["copyright"],
        "toc": "auto",
        "reviewItems": [],
    }
    job = {"id": key, "baseline": "baseline", "format": "docx"}

    def restore():
        saved.write_bytes(json.dumps(info).encode())
        job["analysisHash"] = digest(saved.read_bytes())
        return main.facts(job)["pages"]

    assert restore() == [
        "copyright",
        "dedication",
        "preface",
        "acknowledgments",
        "about-the-author",
    ]
    body = main.Config(
        **config(key), pages=["dedication"], pageText={"dedication": "For Jo"}
    )
    assert main.configuration(job, body)["pageText"] == {"dedication": "For Jo"}
    runs = [
        {
            "kind": "quote",
            "align": "center",
            "runs": [
                {"text": "For ", "marks": [], "href": None},
                {"text": "Jo", "marks": ["bold"], "href": "https://example.org/"},
            ],
        }
    ]
    body = main.Config(
        **config(key), pages=["dedication"], pageText={"dedication": runs}
    )
    assert main.configuration(job, body)["pageText"]["dedication"] == runs
    for invalid in (
        [],
        [[{"text": " "}]],
        [[{"text": "a", "marks": ["script"]}]],
        [[{"text": "ab\x01"}]],
        [[{"text": "hi", "href": "url"}]],
    ):
        with pytest.raises(ValueError):
            main.Config(
                **config(key),
                pages=["dedication"],
                pageText={"dedication": [{"runs": line} for line in invalid]},
            )
    assert json.loads(saved.read_bytes()) == info
    info["elementCounts"] = {"dedication": 1}
    info["chapters"] = {"apply_template": [{"label": "Preface", "detected": True}]}
    assert restore() == ["copyright", "acknowledgments", "about-the-author"]
    info["pageOptionsVersion"] = 2
    assert restore() == ["copyright"]


def test_configure_previews_and_covers(client):
    """What the live preview and a reloaded page ask for."""
    c = client
    key, _ = analyzed(c, manuscript(), "docx")
    info = c.get("/api/analysis/" + key).json()
    assert (
        info["pages"]
        == [
            "title",
            "copyright",
            "dedication",
            "preface",
            "acknowledgments",
            "about-the-author",
        ]
        and info["cover"]
    )
    own = c.get(f"/api/preview/{key}?draft=true&own=true")
    assert "The tide turned." in own.text and "added-title" not in own.text
    style = c.get(f"/api/style/{key}?template=fiction-hearth&body=lora")
    assert style.status_code == 200 and '"Lora"' in style.text
    assert 'url("/api/fonts/' in style.text
    for query in ("template=missing", "template=fiction-hearth&body=cinzel"):
        assert c.get(f"/api/style/{key}?{query}").status_code == 422
    for i, wrong in enumerate(
        (
            {"pages": ["blurb"]},
            {"pages": ["title", "title"]},
            {"pages": ["dedication"]},
            {"pages": ["preface"], "pageText": {"preface": "   "}},
            {"pages": ["preface"], "pageText": {"preface": "a\x01b"}},
            {"pageText": {"dedication": "Hidden text"}},
            {"pages": ["references"], "pageText": {"references": "Not offered"}},
            {"pages": ["title"], "mode": "preserve_formatting", "template": None},
        )
    ):
        post(c, "convert", dict(config(key), **wrong), f"bad{i}", 422)

    def cover(size, kind):
        buf = BytesIO()
        Image.new("RGB", size, "red").save(buf, kind)
        r = c.post(
            "/api/cover/" + key,
            files={"file": ("image", buf.getvalue(), "image/" + kind.lower())},
            data={"revision": 0},
        )
        assert r.status_code == 201, r.text
        return r.json()["coverId"]

    # A visitor may try many covers. Print sizes are reduced, not refused.
    ids = [cover((120, 160), "PNG") for _ in range(6)]
    ids.append(cover((4000, 6000), "JPEG"))
    assert c.get(f"/api/cover/{key}/{ids[0]}").status_code == 404
    kept = c.get(f"/api/cover/{key}/{ids[-1]}")
    assert kept.headers["content-type"] == "image/jpeg"
    with Image.open(BytesIO(kept.content)) as image:
        assert max(image.size) == 2560
    with TestClient(main.app, base_url=ORIGIN) as other:
        assert other.get(f"/api/cover/{key}/{ids[-1]}").status_code == 404
        assert other.get(f"/api/style/{key}?template=fiction-hearth").status_code == 404


CONTACT = {
    "name": "Jo Lee",
    "email": "jo@example.com",
    "topic": "fix",
    "message": "Chapter 2 starts on the wrong page.",
    "turnstileToken": "local-test",
}


def test_contact_sends_one_message(client, monkeypatch):
    from backend.api import contact

    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    assert client.get("/api/contact").json()["available"] is False
    assert client.post("/api/contact", json=CONTACT).status_code == 503
    monkeypatch.setenv("RESEND_API_KEY", "fixture")
    assert client.get("/api/contact").json()["available"] is True
    sent = []

    def reply(request, timeout):
        sent.append(request)
        return BytesIO(b"{}")

    monkeypatch.setattr(contact, "urlopen", reply)
    for changed in [
        {"name": "Jo\nBcc: all@example.com"},
        {"name": " "},
        {"email": "jo"},
        {"email": "a@example.com, b@example.com"},
        {"topic": "spam"},
        {"message": "x" * 5001},
        {"to": "someone@example.com"},
    ]:
        res = client.post("/api/contact", json=CONTACT | changed)
        assert res.status_code == 422, changed
    wrong = CONTACT | {"turnstileToken": "wrong"}
    assert client.post("/api/contact", json=wrong).status_code == 403
    res = client.post("/api/contact", json=CONTACT, headers={"X-CSRF-Token": "no"})
    assert res.status_code == 403
    assert not sent
    for _ in range(2):
        assert client.post("/api/contact", json=CONTACT).status_code == 204
    first, second = sent
    body = json.loads(first.data)
    assert first.full_url == "https://api.resend.com/emails"
    assert first.get_header("User-agent")
    assert body["to"] == ["contact@manupub.com"]
    assert body["reply_to"] == "jo@example.com"
    assert CONTACT["message"] in body["text"]
    key = "Idempotency-key"
    assert first.get_header(key) == second.get_header(key)

    def fail(request, timeout):
        raise TimeoutError()

    monkeypatch.setattr(contact, "urlopen", fail)
    res = client.post("/api/contact", json=CONTACT)
    assert (res.status_code, res.json()["error"]["code"]) == (503, "contact")
