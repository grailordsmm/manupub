"""Anonymous API for loopback development, private staging and production."""

import hmac
import json
import os
import re
import secrets
import time
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated, Literal
from urllib.parse import quote, urlsplit

from fastapi import FastAPI, File, Form, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field, field_validator
from redis.exceptions import RedisError
from starlette.concurrency import run_in_threadpool

from .. import epub, google_fonts
from .. import pages as book_pages
from ..jobs.store import (
    LIMIT,
    REST,
    TERMINAL,
    TTL,
    Problem,
    Store,
    check,
    digest,
    iso,
    snapshot,
    token,
)
from ..workers.engine import TEMPLATE, TEMPLATES
from . import admission, contact

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
store = Store()
COOKIE = "mp_session"
FORMATS = {
    "docx": b"PK\x03\x04",
    "doc": bytes.fromhex("d0cf11e0a1b11ae1"),
    "epub": b"PK\x03\x04",
    "pdf": b"%PDF-",
}
MIMES = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "doc": "application/msword",
    "epub": "application/epub+zip",
    "pdf": "application/pdf",
}
Id = Annotated[str, Field(pattern="^[a-f0-9]{48}$")]
Text = Annotated[str, Field(min_length=1, max_length=300)]
# Control characters cannot be stored in an EPUB.
Name = Annotated[
    str,
    Field(min_length=1, max_length=300, pattern=r"^[^\x00-\x1f\x7f\x{FFFE}\x{FFFF}]+$"),
]


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


class Revision(Strict):
    revision: int = Field(ge=0)


class Job(Revision):
    id: Id


LANGUAGE = "^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{1,8})*$"


class Analysis(Job):
    language: str | None = Field(None, pattern=LANGUAGE, max_length=50)


class Metadata(Strict):
    title: Text
    author: Text
    language: str = Field(pattern=LANGUAGE, max_length=50)
    isbn: Text | None = None
    publisher: Text | None = None


class Decision(Strict):
    issueId: Text
    optionId: Text


class Fonts(Strict):
    title: Literal[*google_fonts.CATALOG] | None = None
    subtitle: Literal[*google_fonts.CATALOG] | None = None
    author: Literal[*google_fonts.CATALOG] | None = None
    headings: Literal[*google_fonts.CATALOG] | None = None
    body: Literal[*google_fonts.BODY] | None = None


PageText = Annotated[
    str,
    Field(
        min_length=1,
        pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f\x7f\x{FFFE}\x{FFFF}]+$",
    ),
]


class PageRun(Strict):
    # Spaces next to styled words are part of the text.
    model_config = ConfigDict(str_strip_whitespace=False)
    text: PageText
    marks: list[Literal["bold", "italic", "underline", "strike"]] = Field(
        default_factory=list, max_length=4
    )

    href: PageText | None = None

    @field_validator("href")
    @classmethod
    def safe_link(cls, value):
        from ..word_simplify import clean_url

        if value is None:
            return None
        url = clean_url(value)
        if not url or not value.startswith(("http://", "https://", "mailto:")):
            raise ValueError("Invalid page link")
        return url


class PageLine(Strict):
    kind: Literal["paragraph", "bullet", "ordered", "quote", "rule"] = "paragraph"
    align: Literal["left", "center", "right"] | None = None
    runs: list[PageRun]


class Config(Job):
    mode: Literal["apply_template", "preserve_formatting", "preserve_layout"]
    template: Literal[*TEMPLATES] | None = None
    fonts: Fonts | None = None
    metadata: Metadata | None = None
    coverId: Id | None = None
    toc: Literal["auto", "preserve"] = "auto"
    autoRepair: bool = True
    outputs: list[Literal["epub"]] = Field(min_length=1, max_length=1)
    wordOverrides: dict[Text, Text] = Field(default_factory=dict, max_length=1000)
    chapters: dict[Text, bool] = Field(default_factory=dict, max_length=1000)
    chapterNames: dict[Text, Name] = Field(default_factory=dict, max_length=1000)
    removeRunning: bool = False
    pageView: Literal["single", "spreads"] = "single"
    pages: list[Literal[*book_pages.CHOICES]] = Field(
        default_factory=list, max_length=len(book_pages.CHOICES)
    )
    pageText: dict[Literal[*book_pages.LABELS], PageText | list[PageLine]] = Field(
        default_factory=dict
    )
    decisions: list[Decision] = Field(default_factory=list, max_length=20)

    @field_validator("pageText")
    @classmethod
    def validate_paragraphs(cls, values):
        for page in values.values():
            if isinstance(page, str):
                continue
            if not any(run.text.strip() for line in page for run in line.runs):
                raise ValueError("Empty book page")
            for line in page:
                if line.kind == "rule" and line.runs:
                    raise ValueError("Divider cannot contain text")
                for run in line.runs:
                    if len(set(run.marks)) != len(run.marks) or re.search(
                        r"[\r\n\x85\u2028\u2029]", run.text
                    ):
                        raise ValueError("Invalid book page run")
        return values


class Ticket(Revision):
    kind: Literal["epub", "report"]


@app.exception_handler(Problem)
async def problem(request, exc):
    return JSONResponse(
        {"error": exc.detail},
        status_code=exc.status,
        headers={"Retry-After": "5"} if exc.status == 429 else {},
    )


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return await problem(
        request, Problem(422, "invalid_request", "Check the request fields.")
    )


@app.exception_handler(RedisError)
async def unavailable(request, exc):
    return await problem(
        request, Problem(503, "unavailable", "Job service unavailable.")
    )


@app.middleware("http")
async def guard(request, call_next):
    if admission.public() and request.url.path.startswith("/api/"):
        try:
            request.state.ip = await run_in_threadpool(admission.admit, store, request)
        except Problem as exc:
            return await problem(request, exc)
        except RedisError as exc:
            return await unavailable(request, exc)
    if request.method not in ("GET", "HEAD"):
        origin = os.getenv("MANUPUB_ORIGIN", "https://localhost:8000")
        csrf = request.cookies.get("mp_csrf", "")
        if (
            request.headers.get("origin") != origin
            or not csrf
            or request.headers.get("x-csrf-token") != csrf
        ):
            return await problem(
                request, Problem(403, "csrf", "Invalid origin or CSRF token.")
            )
        size = request.headers.get(
            "content-length", "0" if request.method == "DELETE" else ""
        )
        maximum = (
            LIMIT
            if request.url.path == "/api/upload"
            else 10_000_000
            if request.url.path.startswith("/api/cover/")
            else 0
        )
        if (
            not size.isascii()
            or not size.isdigit()
            or len(size) > 10
            or int(size) > maximum + 65536
        ):
            return await problem(
                request, Problem(413, "size", "Body length missing or excessive.")
            )
    response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": response.headers["Cache-Control"]
            if request.url.path.startswith("/api/fonts/")
            and response.status_code == 200
            else "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        }
    )
    path = request.url.path
    if admission.production() and not path.startswith(("/api/", "/health/")):
        # Pages of the site itself. Private answers above stay uncached.
        # Next.js names these files by their content, so a copy never goes stale.
        # A missing one must not be kept, or it stays missing after a deploy.
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable"
            if path.startswith("/_next/static/") and response.status_code in (200, 304)
            else "no-cache"
        )
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        if path == "/reader.html" or path.startswith("/samples/"):
            response.headers["X-Robots-Tag"] = "noindex"
    return response


def owner(req):
    return req.cookies.get(COOKIE, "")


def keep_cookies(response, **values):
    for name, value in values.items():
        response.set_cookie(
            name, value, secure=True, httponly=True, samesite="strict", max_age=TTL * 2
        )


def slot(csrf):
    return "mp:active:" + digest(csrf.encode())


def authorized(req, key):
    return store.authorize(key, owner(req))


def browser_admission(request, csrf):
    # Only the explicitly enabled loopback UI can substitute for local form admission.
    if admission.public():
        return None
    secret = os.getenv("MANUPUB_LOCAL_TOKEN")
    origin = urlsplit(os.getenv("MANUPUB_ORIGIN", "https://localhost:8000"))
    if (
        secret
        and os.getenv("MANUPUB_LOCAL_WEB") == "1"
        and request.client
        and request.client.host in ("127.0.0.1", "::1")
        and origin.hostname in ("localhost", "127.0.0.1")
        and request.headers.get("host") == origin.netloc
        and csrf
    ):
        return hmac.digest(
            secret.encode(), ("browser:" + csrf).encode(), "sha256"
        ).hex()
    return None


@app.get("/health/live")
def live():
    return {"live": True}


@app.get("/health/ready")
def ready():
    check(
        admission.public() and admission.ready(store), 503, "unavailable", "Not ready."
    )
    return {"ready": True}


def formats():
    if admission.staging():
        return ["docx", "epub"]
    # PDF needs its own worker. Offer it only while that worker reports in.
    if admission.production() and not store.db.get("mp:heavy"):
        return [name for name in FORMATS if name != "pdf"]
    return list(FORMATS)


@app.get("/api/capabilities")
def capabilities(request: Request, response: Response):
    csrf = request.cookies.get("mp_csrf") or token()
    keep_cookies(response, mp_csrf=csrf)
    current = None
    key = request.cookies.get("mp_job")
    if key and owner(request):
        try:
            current = snapshot(store.renew(key, owner(request)))
            keep_cookies(response, **{COOKIE: owner(request), "mp_job": key})
            store.db.set(slot(csrf), key, ex=TTL)
        except Problem:
            current = None
    return {
        "browserToken": browser_admission(request, csrf),
        "currentJob": current,
        "inputs": formats(),
        "siteKey": os.getenv("TURNSTILE_SITE_KEY") if admission.public() else None,
        "maxBytes": LIMIT,
        "draftIdleSeconds": TTL,
        "templates": TEMPLATES,
        "externalAi": False,
        "outputs": ["epub"],
        "csrfToken": csrf,
        "admission": "turnstile" if admission.public() else "local-only",
        "testing": admission.staging(),
    }


# Separate from capabilities, which would extend the life of an open draft.
@app.get("/api/contact")
def contact_status(request: Request, response: Response):
    csrf = request.cookies.get("mp_csrf") or token()
    keep_cookies(response, mp_csrf=csrf)
    return {
        "available": contact.configured(),
        "browserToken": browser_admission(request, csrf),
        "siteKey": os.getenv("TURNSTILE_SITE_KEY") if admission.public() else None,
        "csrfToken": csrf,
    }


@app.post("/api/contact", status_code=204)
def contact_message(request: Request, form: contact.Message):
    check(contact.configured(), 503, "contact", "Contact form unavailable.")
    if admission.public():
        admission.verify(form.turnstileToken, request.state.ip, "contact")
    else:
        local_admission(request, form.turnstileToken)
    contact.send(form)
    return Response(status_code=204)


@app.post("/api/upload", status_code=201)
def upload(
    request: Request,
    response: Response,
    file: Annotated[UploadFile, File()],
    turnstileToken: Annotated[str, Form()],
    allowExternalAi: Annotated[bool, Form()],
):
    if admission.public():
        admission.verify(turnstileToken, request.state.ip)
    else:
        local_admission(request, turnstileToken)
    session = slot(request.cookies["mp_csrf"])
    with store.lock(session):
        current = store.db.get(session)
        if current:
            with store.lock(current.decode()):
                existing = store.load(current.decode())
                if existing and existing["state"] not in TERMINAL:
                    check(
                        existing["owner"] != digest(owner(request).encode()),
                        429,
                        "session_busy",
                        "Delete your current job first.",
                    )
                    # Without its cookie nobody can open or delete the old book.
                    store.interrupt(existing, "expired")
        result = save_upload(request, response, file, allowExternalAi)
        store.db.set(session, result["id"], ex=TTL)
        return result


def local_admission(request, turnstileToken):
    local = os.getenv("MANUPUB_LOCAL_TOKEN")
    check(
        local
        and request.client
        and request.client.host in ("127.0.0.1", "::1", "testclient")
        and (
            secrets.compare_digest(local.encode(), turnstileToken.encode())
            or secrets.compare_digest(
                (
                    browser_admission(request, request.cookies.get("mp_csrf")) or ""
                ).encode(),
                turnstileToken.encode(),
            )
            and bool(turnstileToken)
        ),
        403,
        "admission",
        "Local admission required.",
    )


def save_upload(request, response, file, allowExternalAi):
    check(not allowExternalAi, 422, "ai_disabled", "External AI is unavailable.")
    fmt = Path(file.filename or "").suffix.lower()[1:]
    check(
        fmt in formats()
        and file.content_type in (MIMES[fmt], "application/octet-stream"),
        415,
        "format",
        "Unsupported source format.",
    )
    check(file.size and file.size <= LIMIT, 413, "size", "Invalid upload size.")
    previous = request.cookies.get("mp_job", "")
    if previous and owner(request):
        j = store.load(previous)
        check(
            not j
            or j["owner"] != digest(owner(request).encode())
            or j["deadline"] <= time.time()
            or j["state"] in TERMINAL,
            429,
            "session_busy",
            "Delete the current session before uploading again.",
        )
    key, secret = token(), token()
    with store.lock(key):
        folder = store.root / key
        folder.mkdir(mode=0o700)
        try:
            (folder / ".manupub").touch()
            from hashlib import sha256

            h = sha256()
            with (folder / ("source." + fmt)).open("xb") as dest:
                size = 0
                while chunk := file.file.read(65536):
                    if not size:
                        check(
                            chunk.startswith(FORMATS[fmt]),
                            415,
                            "signature",
                            "File signature does not match.",
                        )
                    size += len(chunk)
                    check(size <= LIMIT, 413, "size", "Upload too large.")
                    h.update(chunk)
                    dest.write(chunk)
            j = store.create(key, secret, fmt, h.hexdigest())
        except Exception:
            store.purge(folder)
            raise
    keep_cookies(response, **{COOKIE: secret, "mp_job": key})
    return snapshot(j)


def facts(j):
    check(j["baseline"] is not None)
    baseline = store.root / j["id"] / j["baseline"]
    path = baseline / "analysis.json"
    check(
        path.is_file() and digest(path.read_bytes()) == j["analysisHash"],
        409,
        "checkpoint",
        "Analysis unavailable. Upload a new source.",
    )
    info = json.loads(path.read_bytes())
    # Stored analyses from the original title/copyright form outlive deploys.
    # Expose the new choices without modifying the saved baseline.
    if (
        TEMPLATE in info["modes"]
        and "pageOptionsVersion" not in info
        and set(info.get("pages", [])) <= {"title", "copyright"}
    ):
        headings = {
            row["label"].strip().casefold()
            for row in info.get("chapters", {}).get(TEMPLATE, [])
            if row.get("detected")
        }
        info.setdefault("pages", []).extend(
            book_pages.missing_sections(info.get("elementCounts", {}), headings)
        )
    if (
        TEMPLATE in info["modes"]
        and info.get("pageOptionsVersion", 1) < 4
        and j.get("modelHash")
    ):
        from ..model import Book
        from ..word_structure import clean_typing, prepare

        name, expected = model(j, {"removeRunning": bool(j.get("trimmedHash"))})
        raw = (baseline / name).read_bytes()
        check(digest(raw) == expected)
        book = Book.model_validate_json(raw)
        if book.source.format in ("doc", "docx"):
            book = clean_typing(prepare(book)[0])
        book_pages.offer(info, book)
    if j.get("repairReview"):
        info["warnings"] = info["warnings"] + j["warnings"]
        info["reviewItems"].append(
            {
                "issueId": "epub_review",
                "options": ["recheck"],
                "blocking": True,
                "message": "Review EPUB repair settings before resubmitting.",
            }
        )
    return info


@app.get("/api/analysis/{key}")
def analysis(request: Request, key: Id, compact: bool = False):
    with store.lock(key):
        j = authorized(request, key)
        info = facts(j)
        if compact:
            for k in ("wordReview", "wordRoles", "detectedElements"):
                info.pop(k, None)
        return {
            **info,
            "id": key,
            "revision": j["revision"],
            "lastConfig": j.get("config"),
        }


@app.post("/api/cover/{key}", status_code=201)
def cover(
    request: Request,
    key: Id,
    file: Annotated[UploadFile, File()],
    revision: Annotated[int, Form()],
):
    with store.lock(key):
        j = authorized(request, key)
        check(j["revision"] == revision and configurable(j))
        check(
            facts(j)["cover"] and file.size and file.size <= 10_000_000,
            422,
            "cover",
            "This cover can’t be used. Choose a JPG or PNG up to 10 MB.",
        )
        try:
            with Image.open(file.file, formats=["PNG", "JPEG"]) as image:
                if image.width * image.height > 60_000_000 or getattr(
                    image, "is_animated", False
                ):
                    raise ValueError
                data = BytesIO()
                photo = image.format == "JPEG"
                clean = ImageOps.exif_transpose(image).convert("RGB")
                clean.info.clear()
                # Print files are larger than any screen or store needs.
                clean.thumbnail((2560, 2560))
                if photo:
                    clean.save(data, "JPEG", quality=92, subsampling=0)
                else:
                    clean.save(data, "PNG", optimize=True)
        except (ValueError, OSError, Image.DecompressionBombError) as exc:
            raise Problem(
                422, "cover", "We can’t read this picture. Choose another JPG or PNG."
            ) from exc
        # Older tries make way, except the one the current EPUB was made with.
        used = (j.get("config") or {}).get("coverId")
        for old in [k for k in j["covers"] if k != used][: -3 or None]:
            del j["covers"][old]
            (store.root / key / old).unlink(missing_ok=True)
        ident = token()
        (store.root / key / ident).write_bytes(data.getvalue())
        j["covers"][ident] = digest(data.getvalue())
        store.save(j)
        return {"coverId": ident}


@app.get("/api/cover/{key}/{ident}")
def stored_cover(request: Request, key: Id, ident: Id):
    """The author's own cover, so a reloaded page can show it again."""
    with store.lock(key):
        j = authorized(request, key)
        check(ident in j["covers"], 404, "cover", "Cover unavailable.")
        data = (store.root / key / ident).read_bytes()
        kind = "png" if data.startswith(b"\x89PNG") else "jpeg"
        return Response(data, media_type="image/" + kind)


def configurable(j):
    return j["state"] == "awaiting_configuration"


def native(j, mode):
    """An EPUB that keeps its own package, so there are no book settings."""
    return j["format"] == "epub" and mode != TEMPLATE


def model(j, config):
    """The stored book version that a configuration converts."""
    if (config or {}).get("removeRunning"):
        return "book-trimmed.json", j.get("trimmedHash")
    return "book.json", j.get("modelHash")


def configuration(j, body):
    info = facts(j)
    decisions = {d.issueId: d.optionId for d in body.decisions}
    issues = info["reviewItems"]
    if body.wordOverrides:
        allowed = {r["id"] for r in info.get("wordReview", []) if r["editable"]}
        check(
            j["format"] in ("doc", "docx")
            and body.mode == TEMPLATE
            and all(
                k in allowed and v in info.get("wordRoles", [])
                for k, v in body.wordOverrides.items()
            ),
            422,
            "word_review",
            "Use the offered Word elements and a template.",
        )
    offered = {r["id"] for r in info.get("chapters", {}).get(body.mode, [])}
    check(
        body.chapters.keys() | body.chapterNames.keys() <= offered,
        422,
        "chapters",
        "Use the offered chapter choices.",
    )
    check(
        not body.removeRunning
        or bool(info.get("runningMatter"))
        and body.mode != "preserve_layout",
        422,
        "running_matter",
        "This file has no repeated page headers to remove.",
    )
    check(
        body.pageView == "single"
        or bool((info.get("fixedPlan") or {}).get("spreadPages"))
        and body.mode == "preserve_layout",
        422,
        "page_view",
        "This file has no double pages to keep together.",
    )
    check(
        len(set(body.pages)) == len(body.pages)
        and {*body.pages} <= {*info.get("pages", [])}
        and body.pageText.keys() <= set(body.pages)
        and set(body.pages) - {"title", "copyright"} <= body.pageText.keys()
        and (not body.pages or body.mode == TEMPLATE),
        422,
        "pages",
        "Choose a template and enter text for each selected section.",
    )
    check(
        body.fonts is None or body.mode == TEMPLATE,
        422,
        "fonts",
        "Choose a template to use Google Fonts.",
    )
    check(
        body.mode in info["modes"]
        and (
            body.template in info["templates"]
            if body.mode == TEMPLATE
            else body.template is None
        )
        and body.outputs == ["epub"]
        and body.toc == info["toc"]
        and (body.coverId is None or body.coverId in j["covers"])
        and (body.metadata is None) == native(j, body.mode)
        and len(decisions) == len(body.decisions) == len(issues)
        and all(decisions.get(i["issueId"]) in i["options"] for i in issues),
        422,
        "choices",
        "Use the offered settings and resolve all reviews.",
    )
    replace = sorted(set(body.pages) & info.get("existingPages", {}).keys())
    check(
        set(replace) <= body.pageText.keys(),
        422,
        "pages",
        "Enter the replacement text.",
    )
    return {**body.model_dump(), "replacePages": replace}


def submit(request, key, body, action):
    idem = request.headers.get("idempotency-key", "")
    check(0 < len(idem) <= 128, 422, "idempotency", "Supply an Idempotency-Key.")
    fingerprint = digest((action + body.model_dump_json()).encode())
    with store.lock(key):
        j = authorized(request, key)
        if idem in j["keys"]:
            saved = j["keys"][idem]
            check(saved[0] == fingerprint)
            return saved[1]
        check(j["revision"] == body.revision)
        check(len(j["keys"]) < 100, 429, "attempts", "Session attempt limit reached.")
        config = None
        if action == "analyze":
            check(j["state"] == "uploaded")
            j["language"] = body.language
        elif action == "convert":
            check(configurable(j))
            config = configuration(j, body)
        if action == "convert":
            base = store.root / key / j["baseline"]
            name, expected = model(j, config)
            if expected:
                stored = base / name
                check(
                    stored.is_file() and digest(stored.read_bytes()) == expected,
                    409,
                    "checkpoint",
                    "Baseline changed. Upload a new source.",
                )
        store.start(j, action, config)
        answer = snapshot(j)
        j["keys"][idem] = [fingerprint, answer]
        store.save(j, enqueue=True)
        return answer


@app.post("/api/analyze", status_code=202)
def analyze(request: Request, body: Analysis):
    return submit(request, body.id, body, "analyze")


@app.post("/api/convert", status_code=202)
def convert(request: Request, body: Config):
    return submit(request, body.id, body, "convert")


@app.post("/api/jobs/{key}/cancel", status_code=202)
def cancel(request: Request, key: Id, body: Revision):
    with store.lock(key):
        j = authorized(request, key)
        check(j["revision"] == body.revision and j["state"] not in REST)
        store.interrupt(j, "cancelled")
        return snapshot(j)


@app.get("/api/jobs/{key}")
def status(request: Request, key: Id):
    return snapshot(authorized(request, key))


@app.get("/api/jobs/{key}/events")
def events(request: Request, key: Id):
    initial = authorized(request, key)
    cursor = request.headers.get("last-event-id", "0")
    check(
        cursor.isascii() and cursor.isdigit() and len(cursor) <= 15,
        422,
        "cursor",
        "Invalid event cursor.",
    )

    def stream():
        last = int(cursor)
        j = initial
        while True:
            for event in j["events"]:
                if event["sequence"] > last:
                    last = event["sequence"]
                    yield f"id: {last}\nevent: job\ndata: {json.dumps(event)}\n\n"
            if j["state"] in REST:
                return
            time.sleep(0.25)
            try:
                j = authorized(request, key)
            except Problem:
                return

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.get("/api/fonts/{file}")
def font(file: Literal[*google_fonts.FILES]):
    """One bundled font file, for previews and for samples in Configure."""
    return Response(
        google_fonts.read(google_fonts.FILES[file], file),
        media_type=google_fonts.MIME,
        headers={
            "Cache-Control": "public, max-age=86400",
            # The sandboxed reader has no origin of its own.
            "Access-Control-Allow-Origin": "*",
        },
    )


def rendition(path):
    return Response(
        path.read_bytes(),
        media_type="text/html",
        headers={
            "Content-Security-Policy": "sandbox; default-src 'none'; img-src data:; font-src 'self'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
        },
    )


@app.get("/api/preview/{key}")
def preview(
    request: Request,
    key: Id,
    revision: int | None = None,
    source: bool = False,
    draft: bool = False,
    own: bool = False,
):
    with store.lock(key):
        j = authorized(request, key)
        if draft:
            check(configurable(j) and j["baseline"])
            name = "draft-own.html" if own else "draft.html"
            path = store.root / key / j["baseline"] / name
            check(path.is_file(), 404, "draft", "Preview unavailable.")
            return rendition(path)
        # The finished book is previewed from the EPUB itself.
        check(source, 404, "preview", "Preview unavailable.")
        check(j["state"] == "ready" and (revision is None or revision == j["revision"]))
        config = j.get("config") or {}
        check(
            j.get("modelHash") and not native(j, config.get("mode")),
            404,
            "source",
            "Source comparison is unavailable.",
        )
        from ..chapters import apply_outline
        from ..model import Book

        name, expected = model(j, config)
        raw = (store.root / key / j["baseline"] / name).read_bytes()
        check(digest(raw) == expected)
        book = Book.model_validate_json(raw)
        if config.get("mode") != TEMPLATE or j["format"] in ("pdf", "epub"):
            book = apply_outline(book, config.get("chapters", {}))
        report = json.loads(
            (store.root / key / j["published"] / "report.json").read_bytes()
        )
        return {
            "coverPage": bool(report.get("coverPage")),
            "sections": [
                "\n\n".join(
                    "".join(r.text or "\n" for r in b.runs)
                    for root in sec.blocks
                    for b in root.walk()
                    if b.runs
                )
                for sec in book.chapters()
            ],
        }


@app.get("/api/style/{key}")
def style(
    request: Request,
    key: Id,
    template: Literal[*TEMPLATES],
    title: Literal[*google_fonts.CATALOG] | None = None,
    subtitle: Literal[*google_fonts.CATALOG] | None = None,
    author: Literal[*google_fonts.CATALOG] | None = None,
    headings: Literal[*google_fonts.CATALOG] | None = None,
    body: Literal[*google_fonts.BODY] | None = None,
):
    """One design with the visitor's fonts, for the preview in Configure."""
    j = authorized(request, key)
    check(configurable(j))
    # A design depends on the source format only. Assume masked list numbers,
    # because their rule matches nothing in a book without them.
    book = SimpleNamespace(
        source=SimpleNamespace(format=j["format"]),
        blocks=lambda: [SimpleNamespace(listMask=True)],
    )
    fonts = {
        "title": title,
        "subtitle": subtitle,
        "author": author,
        "headings": headings,
        "body": body,
    }
    rules = google_fonts.declare(epub.css(book, template, fonts=fonts))
    return Response(epub.preview_css(template, rules), media_type="text/css")


@app.post("/api/jobs/{key}/ticket")
def ticket(request: Request, key: Id, body: Ticket):
    with store.lock(key):
        j = authorized(request, key)
        check(j["state"] == "ready" and body.revision == j["revision"])
        check(
            body.kind in {a["kind"] for a in j["artifacts"]},
            422,
            "artifact",
            "Artifact unavailable.",
        )
        value = token()
        deadline = min(time.time() + 60, j["deadline"])
        j["tickets"] = {k: v for k, v in j["tickets"].items() if v[2] > time.time()}
        check(len(j["tickets"]) < 20, 429, "tickets", "Too many active tickets.")
        j["tickets"][digest(value.encode())] = [body.kind, body.revision, deadline]
        store.save(j)
        return {"token": value, "expiresAt": iso(deadline)}


def saved_name(j, name):
    """Name the EPUB after the book, without characters that file systems reject."""
    title = ((j.get("config") or {}).get("metadata") or {}).get("title") or ""
    title = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]+', " ", title)
    title = " ".join(title.split()).strip(". ")[:100].strip(". ")
    if not title or name != "book.epub":
        return name
    if re.fullmatch(r"(?:con|prn|aux|nul|com\d|lpt\d)", title, re.IGNORECASE):
        title += " book"
    return title + ".epub"


@app.get("/api/download/{key}")
def download(request: Request, key: Id, kind: Literal["epub", "report"]):
    with store.lock(key):
        j = authorized(request, key)
        auth = request.headers.get("authorization", "")
        value = (
            j["tickets"].get(digest(auth[7:].encode()))
            if auth.startswith("Bearer ")
            else None
        )
        check(
            j["state"] == "ready"
            and value
            and value[:2] == [kind, j["revision"]]
            and value[2] > time.time(),
            404,
            "ticket",
            "Artifact not found.",
        )
        name, mime = (
            ("book.epub", "application/epub+zip")
            if kind == "epub"
            else ("report.json", "application/json")
        )
        payload = (store.root / key / j["published"] / name).read_bytes()
        if kind == "epub" and digest(payload) != j.get("outputHash"):
            store.interrupt(j, "expired")
            raise Problem(410, "expired", "Result unavailable. Upload a new source.")
        response = Response(
            payload,
            media_type=mime,
            headers={
                "Content-Disposition": f'attachment; filename="{name}"; '
                f"filename*=UTF-8''{quote(saved_name(j, name))}"
            },
        )
        # The checked bytes are now owned by this response. Revoke all access
        # under the job lock, including on a subsequent transport disconnect.
        if kind == "epub":
            store.interrupt(j, "expired")
        return response


@app.delete("/api/session/{key}", status_code=204)
def delete(request: Request, key: Id):
    with store.lock(key):
        j = store.load(key)
        check(
            j and j["owner"] == digest(owner(request).encode()),
            404,
            "not_found",
            "Job not found.",
        )
        if j["state"] != "expired":
            store.interrupt(j, "expired")
    return Response(status_code=204)


# Static export only. No access to source files or private job storage.
if admission.production() or (
    not admission.staging() and os.getenv("MANUPUB_LOCAL_WEB") == "1"
):
    app.mount(
        "/",
        StaticFiles(
            directory=Path(__file__).resolve().parents[2] / "apps/web/out", html=True
        ),
        name="web",
    )
