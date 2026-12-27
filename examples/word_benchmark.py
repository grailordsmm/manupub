"""Run local Word accuracy evaluation. Never report manuscript text or paths."""

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.word import extract
from backend.word_patterns import CALIBRATION
from backend.word_review import BACK_HEADS, FRONT_HEADS, OPTIONS
from backend.word_structure import prepare

from .word_cases import cases

GROUPS = {
    "front": {
        *FRONT_HEADS,
        "book-title",
        "subtitle",
        "tagline",
        "half-title",
        "author-name",
        "publisher",
        "copyright",
        "isbn",
        "dedication",
        "epigraph",
        "contents-title",
        "toc-entry",
    },
    "back": set(BACK_HEADS),
    "listsAndTables": {"list", "table"},
}


def labeled(split, folder, corpus):
    if corpus:
        seen = set()
        for manifest in sorted(corpus.glob("*.json")):
            truth = json.loads(manifest.read_text(encoding="utf8"))
            path = (corpus / truth["file"]).resolve()
            if not path.is_relative_to(corpus.resolve()) or path.suffix.lower() not in (
                ".doc",
                ".docx",
            ):
                raise ValueError("Expected a local Word file inside the corpus")
            digest = sha256(path.read_bytes()).hexdigest()
            if truth["sha256"] != digest or digest in seen:
                raise ValueError("Stale or duplicate reference")
            seen.add(digest)
            yield path, dict(truth, group="external")
    else:
        for doc, truth in cases(split):
            path = folder / "synthetic.docx"
            doc.save(path)
            yield path, truth


def ratio(a, b):
    return round(a / b, 4) if b else None


def metrics(tp, predicted, expected):
    return {
        "correct": tp,
        "predicted": predicted,
        "expected": expected,
        "precision": ratio(tp, predicted),
        "recall": ratio(tp, expected),
        "f1": ratio(2 * tp, predicted + expected),
    }


class Results:
    def __init__(self):
        self.books = self.perfect = self.chapters_exact = 0
        self.tp = Counter()
        self.predicted = Counter()
        self.expected = Counter()
        self.boundaries = Counter()
        self.metadata = Counter()
        self.rated = defaultdict(list)
        self.fit = {"candidates": defaultdict(Counter), "roles": defaultdict(Counter)}

    def add(self, truth, source, prepared=None):
        rows = []
        if prepared is None:
            book, _ = prepare(source, rows=rows)
        else:
            book, rows = prepared

        def content(b):
            return [(x.id, x.runs) for x in b.blocks()]

        if content(book) != content(source):
            raise ValueError("Source runs changed during interpretation")
        # Align against input blocks, including objects, independently of review rows.
        ids = [
            b.id
            for s in source.sections
            for b in s.blocks
            if b.type != "paragraph"
            or any((r.text or "").strip() or r.noteId for r in b.runs)
        ]
        expected = truth["roles"]
        if not isinstance(expected, list) or not set(expected) <= {
            *OPTIONS,
            "image",
            "table",
            "list",
            "unclassified",
        }:
            raise ValueError("Invalid role annotations")
        if "lines" in truth:
            extracted = [
                "".join(r.text or "\n" for r in b.runs)
                for b in source.blocks()
                if b.runs
            ]
            if extracted != truth["lines"]:
                raise ValueError("Input text differs from reference lines")
        if not ids or len(ids) != len(expected):
            raise ValueError(
                f"Expected {len(expected)} annotations for {len(ids)} visible blocks"
            )
        assigned = {r["id"]: r for r in rows}
        actual = [assigned.get(i, {}).get("role", "unclassified") for i in ids]
        boundaries = set(truth["chapters"])
        if (
            not all(type(i) is int for i in boundaries)
            or len(boundaries) != len(truth["chapters"])
            or not boundaries <= set(range(len(ids)))
        ):
            raise ValueError("Chapter index outside manuscript")
        starts = {s.blocks[0].id for s in book.sections if s.role == "chapter"}
        predicted = {j for j, i in enumerate(ids) if i in starts}
        self.books += 1
        self.chapters_exact += boundaries == predicted
        self.boundaries.update(
            correct=len(predicted & boundaries),
            predicted=len(predicted),
            expected=len(boundaries),
        )
        correct = actual == expected and predicted == boundaries
        for k in ("title", "author"):
            if k in truth:
                matched = truth[k] == getattr(book.metadata, k)
                self.metadata[k] += matched
                self.metadata[k + "_total"] += 1
                correct &= matched
        self.perfect += correct
        for j, (gold, guess) in enumerate(zip(expected, actual, strict=True)):
            right = gold == guess
            self.expected[gold] += 1
            self.predicted[guess] += 1
            self.tp[gold] += right
            row = assigned.get(ids[j])
            if not row:
                continue
            self.observe(
                "roles", guess + "/" + row["confidence"], right, row.get("score")
            )
            if candidate := row.get("candidate"):
                self.observe(
                    "candidates",
                    candidate["pattern"],
                    j in boundaries,
                    candidate["patternScore"],
                )
        return book, rows

    def observe(self, group, key, correct, score):
        self.fit[group][key].update(right=int(correct), total=1)
        if score is not None:
            self.rated[group].append((score, int(correct)))

    def calibration(self):
        return {
            group: {k: [v["right"], v["total"]] for k, v in sorted(items.items())}
            for group, items in self.fit.items()
        }

    def report(self):
        if not self.books:
            raise ValueError("No labeled books")
        per_role = {
            role: metrics(self.tp[role], self.predicted[role], self.expected[role])
            for role in sorted(self.predicted.keys() | self.expected.keys())
        }
        rates = {}
        for kind, cells in self.fit.items():
            rows = self.rated[kind]
            bins = defaultdict(list)
            for p, y in rows:
                bins[int(p * 10)].append(p - y)
            rates[kind] = {
                "scored": len(rows),
                "total": sum(c["total"] for c in cells.values()),
                "brier": ratio(sum((p - y) ** 2 for p, y in rows), len(rows)),
                "calibrationError": ratio(
                    sum(abs(sum(b)) for b in bins.values()), len(rows)
                ),
            }
        return {
            "books": self.books,
            "exactBooks": self.perfect,
            "exactChapterLists": self.chapters_exact,
            "metadata": {
                k: ratio(self.metadata[k], self.metadata[k + "_total"])
                for k in ("title", "author")
            },
            "chapterBoundaries": metrics(
                self.boundaries["correct"],
                self.boundaries["predicted"],
                self.boundaries["expected"],
            ),
            "blockAccuracy": ratio(sum(self.tp.values()), sum(self.expected.values())),
            "macroF1": ratio(sum(m["f1"] for m in per_role.values()), len(per_role)),
            "elementGroups": {
                name: metrics(
                    sum(self.tp[k] for k in keys),
                    sum(self.predicted[k] for k in keys),
                    sum(self.expected[k] for k in keys),
                )
                for name, keys in GROUPS.items()
            },
            "perRole": per_role,
            "calibration": rates,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    opts = parser.add_mutually_exclusive_group()
    opts.add_argument("--fit", action="store_true")
    opts.add_argument("--corpus", type=Path)
    parser.add_argument(
        "--baseline",
        action="store_true",
        help="Disable only the new chapter promotions",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    split = "calibration" if args.fit else "evaluation"
    if args.fit and args.baseline:
        parser.error("--baseline cannot be used with --fit")
    if args.fit or args.baseline:
        CALIBRATION.update(candidates={}, roles={})
    total = Results()
    groups = defaultdict(Results)
    training = []
    with TemporaryDirectory() as folder:
        for path, truth in labeled(split, Path(folder), args.corpus):
            data = path.read_bytes()
            book = extract(path, language=truth.get("language", "en"))
            prepared = total.add(truth, book)
            groups[truth["group"]].add(truth, book, prepared)
            if args.fit:
                training.append((truth, book))
            if path.read_bytes() != data:
                raise ValueError("Source file changed")
    report = total.report()
    print(json.dumps({k: v for k, v in report.items() if k != "perRole"}, indent=2))
    output = {
        "dataset": "external" if args.corpus else "synthetic-" + split,
        "baseline": args.baseline,
        "overall": report,
        "groups": {k: r.report() for k, r in groups.items()},
    }
    if args.fit:
        output = total.calibration()
        CALIBRATION["candidates"] = output["candidates"]
        # Measure final role reliability with the fitted candidate policy enabled.
        final = Results()
        for truth, book in training:
            final.add(truth, book)
        output["roles"] = final.calibration()["roles"]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf8") as f:
        json.dump(output, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
