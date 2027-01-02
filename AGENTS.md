# Manupub Development Guide

Manupub is a public, anonymous, single-page eBook formatter and converter. This file indexes the development source of truth. These are design contracts, not evidence of working software.

## Workflow

1. Check `git status -sb` and any uncommitted changes in files you may touch before editing. Read `git log` for recent work and its reasons.
2. Preserve existing work. Do not discard edits you did not make or include unrelated changes in a commit.
3. Commit only when the user asks. Name a commit with one lowercase verb, a colon and 3 to 5 words on what it is about, such as `updated: landing page ui layout`. Use added, updated, fixed, optimized, renamed or deleted. Below the name, say briefly what changed and why, which checks passed and which were skipped.
4. Record open work and known problems under [open items](specs/ROADMAP.md#open-items). Remove each one once it is resolved.

## Reading Order

Start with [product scope](specs/PRODUCT-SPEC.md) and [milestones](specs/ROADMAP.md). Follow the relevant contract before editing.

| Question | Owner |
|---|---|
| What does the visitor see? | [UI and UX](specs/UI-UX-SPEC.md) and [design system](specs/DESIGN-SYSTEM.md) |
| Where does code run and which tools belong there? | [Architecture](specs/ARCHITECTURE.md) and [stack](specs/TECH-STACK.md) |
| Which stage runs next and what crosses the network? | [Orchestration](specs/ORCHESTRATION.md) and [API](specs/API-SPEC.md) |
| How is each source represented? | [Pipelines](specs/CONVERSION-PIPELINES.md) and [Book JSON](specs/BOOK-SCHEMA.md) |
| What may change in the book? | [Formatting](specs/FORMATTING-ENGINE.md), [AI](specs/AI-ENGINE.md) and [validation](specs/VALIDATION-REPAIR.md) |
| How do we protect files and release changes? | [Security](specs/SECURITY.md), [testing](specs/TESTING.md) and [deployment](specs/DEPLOYMENT.md) |

## Working Rules

- Use the [planning discussion](https://chatgpt.com/share/6b287d00-7b0c-83ec-a04e-a1bf3546a193) for context. The final architecture review supersedes conflicting earlier suggestions. The preceding three answers supply design, AI and stack details. Earlier explicit web and no-login requirements still apply.
- Follow later user decisions. Update the owning spec, affected examples and acceptance tests together. Resolve conflicts at the owner. Keep provisional choices distinguishable from verified capabilities.
- Start with conversion fixtures and the engine. Keep parsers, formatting, packaging and validation independently testable. Never replace source files, silently drop content or expose unfinished routes.
- Keep real manuscripts, temporary output, credentials and provider payloads outside version control. Use synthetic or authorized fixtures.
- Run tests only for major changes, and only those that cover the change. For minor ones, such as styling, wording or a small fix, run no test suite. Never run conversions or EPUBCheck for a change to the interface alone. See [when to test](specs/TESTING.md#when-to-test).
- Before fixing a conversion failure, add a synthetic [regression case](specs/TESTING.md#conversion-regressions) that fails because of it. Then run `python tools/check.py`, which picks the tests for the changed files.
- When the same working mistake happens twice, propose one short rule against it here. Replace or remove rules that no longer help.
- Document what actually passed, what was skipped and why. Do not claim release readiness from a prototype or a valid EPUB alone. See the [local development instructions](specs/DEVELOPMENT.md) for commands.
