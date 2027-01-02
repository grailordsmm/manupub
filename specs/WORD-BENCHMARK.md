# Word Manuscript Detection Benchmark

## Local Evaluation on 2026-12-28

The [pattern rules](FORMATTING-ENGINE.md#patterns-across-a-manuscript) ran on the same fixed set of 100 synthetic DOCX files. These files also guided the changes, so the scores show regression coverage and not accuracy on unseen books. The benchmark stops at structure detection. It cannot establish real-world accuracy, final EPUB fidelity or release readiness.

| Measure | Promotions disabled | Promotions enabled |
|---|---:|---:|
| Macro F1 across block roles | 91.43% | 99.74% |
| Correct role across 3,769 blocks | 92.92% | 99.47% |
| Correct chapter starts out of 549 | 335 | 549 |
| Extra chapter starts | 0 | 0 |
| Chapter F1 | 75.79% | 100% |
| Books with every chapter start correct | 45 | 100 |
| Books with every scored decision correct | 45 | 90 |

Section-title F1 was 96.48%. The ten remaining books are all academic and miss one section title each. The [independent set](#independent-authorized-manuscripts) is still needed to test real manuscripts.

Extraction of a synthetic 30-chapter DOCX took a median 0.54 seconds against 0.84 at commit 580cfbf. A 60-page native PDF took 4.98 seconds against 5.03. Peak memory did not change. These are three local runs each on one computer.

## Earlier Evaluation on 2026-12-26

The [pattern rules](FORMATTING-ENGINE.md#patterns-across-a-manuscript) improved chapter recall on a fixed set of 100 synthetic DOCX files. The **95% macro F1 target remains open**. All reference lines matched, and ordered block IDs and runs survived interpretation in both runs. The benchmark stops at structure detection. It cannot establish real-world accuracy, final EPUB fidelity or release readiness.

| Measure | Promotions disabled | Promotions enabled |
|---|---:|---:|
| Macro F1 across block roles | 89.54% | 91.15% |
| Correct role across 3,769 blocks | 83.92% | 90.50% |
| Correct chapter starts out of 549 | 335 | 459 |
| Extra chapter starts | 0 | 0 |
| Chapter precision | 100% | 100% |
| Chapter recall | 61.02% | 83.61% |
| Chapter F1 | 75.79% | 91.07% |
| Books with every chapter start correct | 45 | 80 |
| Books with every scored decision correct | 35 | 66 |
| Titles matched / authors matched | 100 / 100 | 100 / 100 |

The control disables only the new pattern-based chapter promotions in the same build. Both runs use the same reference labels and no manual review, AI or network. The comparison isolates the additional chapter decisions.

| Generated layout | Books | Chapters found / expected | All starts correct | All decisions correct |
|---|---:|---:|---:|---:|
| Styled | 15 | 84 / 84 | 15 | 15 |
| Raw | 15 | 84 / 84 | 15 | 15 |
| Mixed | 15 | 76 / 76 | 15 | 11 |
| Nonfiction | 15 | 92 / 92 | 15 | 15 |
| Memoir | 10 | 0 / 52 | 0 | 0 |
| Academic | 10 | 20 / 58 | 0 | 0 |
| Poetry | 5 | 26 / 26 | 5 | 5 |
| Inconsistent | 10 | 54 / 54 | 10 | 0 |
| Unconventional | 5 | 23 / 23 | 5 | 5 |

The memoir layout interleaves plain chapter names and subsection names in contents without reliable chapter anchors. Matches stay unchecked for review. Academic examples put an early subsection last in contents, so the sequence check rejects that evidence. The few explicit headings survive. Mixed and inconsistent layouts include short sections styled like chapters. Section-title F1 was 56.59%. These results describe the particular layouts tested. Each group has only a small number of related structures.

## How to Reproduce

Run from the project root with the [local Python environment](DEVELOPMENT.md). Choose fresh paths for each run. The command refuses to overwrite an existing report.

```powershell
python -m examples.word_benchmark --baseline --out out/word-patterns/baseline-new.json
python -m examples.word_benchmark --out out/word-patterns/evaluation-new.json
python -m examples.word_benchmark --fit --out out/word-patterns/calibration-new.json
```

[The generator](../examples/word_cases.py) records expected text, roles, chapter starts and metadata when composing each input, before detection. Calibration uses seed 7193 and evaluation uses 9281. Each split has 100 books with the mix above. Evaluation adds different vocabulary, tabbed contents, quoted openings and small heading size variations. The two splits share generator logic. They represent synthetic English layouts with 19 reference roles from the wider 43-category inventory. The DOCX test set does not measure binary DOC normalization. Exercise that separately with the [Word tests](TESTING.md#word-preset-rendering).

Use calibration cases for development. `--fit` clears the in-process table, counts correct and total candidate decisions, then measures final roles with the fitted chapter policy enabled. Its console summary describes the first pass. Compare the JSON it writes with [the versioned counts](../backend/word_calibration.json) and review changes before replacing them. Fitting never writes into the application. Keep evaluation labels and thresholds fixed during comparison. Use a fresh independent set to assess changes prompted by these results.

## What the Numbers Mean

* [The evaluator](../examples/word_benchmark.py) aligns by source block ID. Each visible top-level block counts once. Native lists and tables each count as one object. Precision divides correct predictions by all predictions, recall divides them by all expected instances, and F1 takes the harmonic mean. A zero denominator returns null. Macro F1 weights each role in the union of predicted and expected labels equally. This run included an extra predicted dialogue label with zero reference examples.
* Chapter starts refer to chapter sections only. Exact chapter lists require identical start positions. Labels in navigation, other section boundaries, nesting, typography and rendered pages require separate tests. A book scores as exact only if all roles, all chapter starts and any supplied title and author match. A recommended but unchecked start counts as missed.
* The report includes per-role and grouped front matter, back matter and list/table scores. Grouped counts still require the correct individual role. These are role groups, so an ordinary paragraph inside a preface retains its own role.
* The engine uses `(correct + 1) / (total + 2)` rounded to four decimals for each candidate pattern and each final role/confidence pair. Fewer than 20 observations produce no score. The candidate score alone controls the extra chapter actions. Scores describe performance within synthetic examples. They cannot guarantee correctness for an upload.
* The evaluation scored 255 of 255 chapter candidates and 3,691 of 3,769 role assignments. Brier score was 0.0462 for candidates and 0.0333 for roles. Expected calibration error was 0.0208 and 0.0139 respectively. Brier score averages squared probability errors. Calibration error weights the absolute gap between mean score and observed accuracy in each of ten equal-width bins by its share of scored predictions. Lower is better for both.

## Independent, Authorized Manuscripts

Keep private files and annotations outside the checkout. Use a separate local folder for authorized evaluation only. Put one UTF-8 JSON file next to each DOCX or DOC. Supply the actual SHA-256 digest in lowercase, for example with `(Get-FileHash .\sample.docx -Algorithm SHA256).Hash.ToLowerInvariant()`. DOC requires the local POI setup and uses the same normalization as uploads.

```json
{
  "file": "sample.docx",
  "sha256": "<replace with the file digest>",
  "language": "en",
  "roles": ["chapter-title", "opening-paragraph"],
  "chapters": [0],
  "lines": ["Chapter One", "We went out."]
}
```

Have a reviewer record the intended [roles](../backend/word_review.py) in visible top-level source order, including native `image`, `table` and `list` objects. Skip blank paragraphs and use zero-based indexes in `chapters`. Mark the first block of each chapter, including the number when the title is separate. Use optional `title` and `author` for exact metadata checks. For an independent extraction check supply `lines` in block traversal order, including nested blocks with runs, preserving spaces and using `\n` for inline breaks. Without `lines` only the source-file and before/after interpretation checks apply to text integrity.

```powershell
python -m examples.word_benchmark --corpus "D:\Private\AuthorizedWord" --out out/word-patterns/independent.json
```

The evaluator rejects stale or duplicate source digests, unknown roles, mismatched block counts, invalid chapter positions and differing reference lines. Output contains aggregate scores only. Keep private evaluation separate from calibration. Before making a field accuracy claim, verify the target of at least 95% macro F1 and zero unexplained text loss on an independent, human-reviewed mix of real uploads, and inspect missed chapters and any extra starts separately.


## 2026-12-28 Local Follow-Up

On the same 100 synthetic evaluation layouts, the revised rules found 549 of 549 chapters with no extra starts in both modes. Template macro F1 was 97.04%, block accuracy 95.28%, and 66 books matched every scored decision. Inferred sustained-prose matches require review. The earlier evaluation informed these changes, so this is regression evidence only. Candidate calibration error rose to 0.0707 on the 241 scored candidates of 293. Keep the original calibration unchanged until independently evaluated.
