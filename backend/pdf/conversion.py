"""Publish a verified reflow, with one checked original-page alternative."""

from .. import epub
from ..quality import ReviewRequired
from ..reasons import Refusal
from ..source_check import attach
from .fixed import fixed
from .reflow import PAGE_ISSUES, extract_pdf


def original_pages(source, output, reason, **options):
    # Recovery must always deliver the original page pictures promised below.
    report = fixed(source, output, recovery=True, **options)
    report["recovery"] = {"reason": reason, "method": "original_pages"}
    report["warnings"].insert(
        0,
        {
            "code": "pdf_fixed_recovery",
            "message": "We couldn’t verify the version with resizable text. This EPUB uses images of the original PDF pages. "
            "This edition keeps the original layout and cover. Design changes, chapter edits and added pages aren’t included.",
        },
    )
    return report


def publish(source, book, mode, output, *, auto=True, stage=None, **options):
    last = None

    def progress(state):
        nonlocal last
        # The reflow comparison can still require a new validation cycle.
        # Only the accepted edition may enter the final job stage.
        if state != "quality_checking" and stage:
            stage(state)
            last = state

    try:
        report = epub.convert(book, mode, output, auto=auto, stage=progress, **options)
    except (Refusal, ReviewRequired) as exc:
        if not auto or isinstance(exc, Refusal) and exc.code != "content_check":
            raise
        reason = exc.code if isinstance(exc, Refusal) else "epubcheck"
    else:
        if stage:
            stage("quality_checking")
        report["layout"] = "reflowable"
        if any(w.code == "pdf_rebuilt" for w in book.warnings):
            report["recovery"] = {"reason": "content_check", "method": "source_blocks"}
        return report

    if last == "validating_epub":
        stage("repairing")
    return original_pages(
        source,
        output,
        reason,
        expected_source=book.source.id,
        stage=stage,
        **book.metadata.model_dump(exclude={"coverAssetId"}),
    )


def convert_pdf(
    source, mode, output, *, auto=True, remove_running=False, fonts=None, **metadata
):
    try:
        book, stats = extract_pdf(
            source,
            remove_running=remove_running,
            extract_fonts=mode == "preserve",
            **metadata,
        )
    except Refusal as exc:
        if not auto or exc.code not in PAGE_ISSUES | {
            "pdf_no_text",
            "content_check",
            "pdf_too_long",
        }:
            raise
        return original_pages(source, output, exc.code, **metadata)
    report = publish(source, book, mode, output, auto=auto, fonts=fonts)
    attach(report, source, book, output)
    report["analysis"] = stats
    return report
