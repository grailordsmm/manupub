"""Revisioned local jobs. Redis owns state. Only opaque identifiers enter RQ."""

import json
import os
import re
import secrets
import shutil
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

import psutil
from redis import Redis
from rq import Queue
from rq.serializers import JSONSerializer

REST = {"uploaded", "awaiting_configuration", "ready", "failed", "cancelled", "expired"}
NEXT = {
    "validating": {"extracting"},
    "extracting": {"analyzing"},
    "analyzing": {"awaiting_configuration"},
    "formatting": {"generating"},
    "generating": {"validating_epub"},
    "validating_epub": {"repairing", "quality_checking"},
    "repairing": {"validating_epub"},
    "quality_checking": {"ready"},
}
LIMIT = int(os.getenv("BOOKHIIV_MAX_BYTES", "50000000"))
QUEUE_LIMIT = int(os.getenv("BOOKHIIV_QUEUE_LIMIT", "50"))
LEASE = 20
# An open draft can renew while the author edits. A finished result never can.
TTL = 600
DELIVERY_SECONDS = 60
TERMINAL = {"failed", "cancelled", "expired"}
if not 0 < LIMIT <= 50_000_000:
    raise ValueError("Invalid service limits")


def token():
    return secrets.token_hex(24)


def digest(data):
    return sha256(data).hexdigest()


def iso(t):
    return datetime.fromtimestamp(t, UTC).isoformat().replace("+00:00", "Z")


def error(code, message, stage="request", retryable=False):
    return {"code": code, "message": message, "stage": stage, "retryable": retryable}


class Problem(Exception):
    def __init__(self, status, code, message):
        self.status = status
        self.detail = error(code, message, retryable=status in (429, 503))


def check(ok, status=409, code="conflict", message="Job state or revision changed."):
    if not ok:
        raise Problem(status, code, message)


def snapshot(j):
    return {
        **{
            k: j[k]
            for k in (
                "id",
                "revision",
                "sequence",
                "state",
                "artifacts",
                "warnings",
                "error",
            )
        },
        "progress": None,
    }


def transition(j, state):
    j.update(state=state, sequence=j["sequence"] + 1)
    j["events"].append(snapshot(j))
    j["events"] = j["events"][-64:]


def stop_process(j):
    if not j.get("process"):
        return
    pid, started = j["process"]
    try:
        parent = psutil.Process(pid)
        if parent.create_time() != started:
            return
        children = parent.children(recursive=True)
        for proc in [parent, *children]:
            try:
                proc.kill()
            except psutil.NoSuchProcess:
                pass
        psutil.wait_procs([parent, *children], timeout=2)
    except psutil.NoSuchProcess:
        pass


class Store:
    def __init__(self):
        self.db = Redis.from_url(
            os.getenv("BOOKHIIV_REDIS", "redis://127.0.0.1:6379/0"),
            socket_connect_timeout=2,
            socket_timeout=4,
        )
        self.root = Path(os.getenv("BOOKHIIV_STORAGE", "out/jobs")).resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)

    def queue(self, heavy):
        return Queue(
            "bookhiiv-heavy" if heavy else "bookhiiv-standard",
            connection=self.db,
            serializer=JSONSerializer,
        )

    @contextmanager
    def lock(self, key):
        with self.db.lock("bh:lock:" + key, timeout=30, blocking_timeout=6):
            yield

    def load(self, key):
        raw = self.db.get("bh:job:" + key)
        return json.loads(raw) if raw else None

    def depth(self):
        return self.queue(False).count + self.queue(True).count

    def save(self, j, enqueue=False):
        if enqueue:
            with self.lock("admission"):
                return self._save(j, True)
        return self._save(j, False)

    def _save(self, j, enqueue):
        if j["state"] != "expired" and j["deadline"] <= time.time():
            self.interrupt(j, "expired")
            return
        with self.db.pipeline() as pipe:
            if enqueue:
                queue = self.queue(j["format"] == "pdf")
                check(
                    self.depth() < QUEUE_LIMIT,
                    429,
                    "queue_full",
                    "Queue full. Try again later.",
                )
                j.update(task=token(), lease=None, process=None, queued=time.time())
                queue.enqueue_call(
                    "backend.workers.runner.execute",
                    args=(j["id"], j["revision"], j["task"]),
                    job_id=j["task"],
                    timeout=360,
                    ttl=max(1, int(j["deadline"] - time.time())),
                    result_ttl=0,
                    failure_ttl=60,
                    pipeline=pipe,
                )
            pipe.set("bh:job:" + j["id"], json.dumps(j), exat=int(j["deadline"]) + 600)
            pipe.execute()

    def create(self, key, owner, fmt, checksum):
        j = {
            "id": key,
            "owner": digest(owner.encode()),
            "format": fmt,
            "checksum": checksum,
            "revision": 0,
            "sequence": 0,
            "events": [],
            "artifacts": [],
            "warnings": [],
            "error": None,
            "deadline": time.time() + DELIVERY_SECONDS,
            "keys": {},
            "covers": {},
            "tickets": {},
            "baseline": None,
            "task": None,
            "lease": None,
            "process": None,
        }
        transition(j, "uploaded")
        self.save(j)
        return j

    def authorize(self, key, secret):
        j = self.load(key)
        check(
            j and secrets.compare_digest(j["owner"], digest(secret.encode())),
            404,
            "not_found",
            "Job not found.",
        )
        check(
            j["state"] != "expired" and j["deadline"] > time.time(),
            410,
            "expired",
            "This book is no longer available.",
        )
        return j

    def renew(self, key, secret):
        with self.lock(key):
            j = self.authorize(key, secret)
            check(j["state"] not in TERMINAL, 410, "expired", "This session ended.")
            if j["state"] != "awaiting_configuration":
                return j
            j["deadline"] = time.time() + TTL
            self.save(j)
            return j

    def start(self, j, action, config=None):
        if action == "convert":
            j["config"] = config
        if action != "analyze" or j["state"] != "uploaded":
            j["revision"] += 1
        j.update(
            action=action,
            artifacts=[],
            tickets={},
            warnings=[],
            error=None,
            published=None,
            repairReview=False,
            deadline=time.time() + TTL,
        )
        transition(j, "validating" if action == "analyze" else "formatting")

    def interrupt(self, j, state):
        old = j.copy()
        # Keep only an authorization marker and a safe terminal status. In
        # particular, drop all edits, metadata, cover references and tickets.
        j.clear()
        j.update({k: old[k] for k in ("id", "owner", "revision", "sequence")})
        j.update(
            events=[],
            warnings=[],
            artifacts=[],
            tickets={},
            keys={},
            covers={},
            baseline=None,
            task=None,
            lease=None,
            process=None,
            error=old.get("error") if state == "failed" else None,
            deadline=time.time() + (0 if state == "expired" else DELIVERY_SECONDS),
        )
        transition(j, state)
        try:
            self.save(j)
            stop_process(old)
            if old.get("task") and not old.get("lease"):
                queue = self.queue(old["format"] == "pdf")
                queue.remove(old["task"])
                queued = queue.fetch_job(old["task"])
                if queued:
                    queued.delete()
        finally:
            self.purge(self.root / j["id"])

    def purge(self, directory):
        try:
            if os.name == "nt" and os.getenv("BOOKHIIV_PROFILE") == "staging":
                import ctypes

                for marker in (
                    directory.glob("*/sandbox")
                    if directory.parent == self.root
                    else [directory / "sandbox"]
                ):
                    if marker.exists() and re.fullmatch(
                        "[a-f0-9]{48}", marker.parent.name
                    ):
                        ctypes.windll.userenv.DeleteAppContainerProfile(
                            "BookHiiv." + marker.parent.name
                        )
            # A locked item must not keep unrelated files from being removed.
            errors = []
            shutil.rmtree(directory, onexc=lambda _fn, _path, exc: errors.append(exc))
            if errors and directory.exists():
                raise errors[0]
        except FileNotFoundError:
            return
        except OSError:
            if directory.parent != self.root and directory.parent.exists():
                (directory.parent / (".purge-" + directory.name)).touch()
            if directory.parent == self.root and directory.is_dir():
                (directory / ".bookhiiv").touch(exist_ok=True)
            self.db.set("bh:overdue", "1", ex=30)
            print("ALERT cleanup_overdue", flush=True)

    def sweep(self):
        for directory in self.root.iterdir():
            key = directory.name
            if (
                not re.fullmatch("[0-9a-f]{48}", key)
                or not directory.is_dir()
                or directory.is_symlink()
                or not (directory / ".bookhiiv").is_file()
                and any(directory.iterdir())
            ):
                continue
            with self.lock(key):
                j = self.load(key)
                for marker in directory.glob(".purge-*"):
                    lease = marker.name.removeprefix(".purge-")
                    if re.fullmatch("[a-f0-9]{48}", lease):
                        self.purge(directory / lease)
                        if not (directory / lease).exists():
                            marker.unlink(missing_ok=True)
                now = time.time()
                # When retention shrinks, allow existing books one new window.
                limit = (
                    DELIVERY_SECONDS
                    if j and j["state"] in ("uploaded", "ready")
                    else TTL
                )
                if j and j["state"] not in TERMINAL and j["deadline"] > now + limit:
                    j["deadline"] = now + limit
                    self.save(j)
                if not j or j["state"] in TERMINAL:
                    self.purge(directory)
                elif j["deadline"] <= now:
                    self.interrupt(j, "expired")
                elif j.get("lease") and j["heartbeat"] + LEASE <= now:
                    j["error"] = error(
                        "worker_lost",
                        "The conversion stopped unexpectedly. Try again.",
                        j["state"],
                        True,
                    )
                    self.interrupt(j, "failed")
                elif j.get("task") and not j.get("lease") and now - j["queued"] > 60:
                    queue = self.queue(j["format"] == "pdf")
                    if j["task"] not in queue.job_ids:
                        self.save(j, enqueue=True)
