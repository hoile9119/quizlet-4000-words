# Phase 2: Translator - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-21
**Phase:** 2-Translator
**Areas discussed:** Request pacing

---

## Request Pacing

### Question 1: Proactive delays vs. fire fast

| Option | Description | Selected |
|--------|-------------|----------|
| Fire fast + backoff only | No proactive sleep. Send requests as fast as possible. Exponential backoff kicks in only when Google returns a 429/error. 600 words could complete in under a minute. | ✓ |
| Proactive delay like Phase 1 | Sleep 1-2s between every translation call. Mirrors Phase 1's polite-delay pattern. Safer against throttling, but adds 10+ minutes per run. | |

**User's choice:** Fire fast + backoff only
**Notes:** Translation API is different from scraping a public website — reactive backoff is the right fit here.

### Question 2: Retry behavior on rate-limit error

| Option | Description | Selected |
|--------|-------------|----------|
| 3 retries, 2/4/8s backoff | Retry up to 3 times with exponential backoff. Skip and log after 3 failures. Matches TRAN-03. | ✓ |
| 5 retries, longer backoff | Retry up to 5 times: 2s, 4s, 8s, 16s, 32s. More persistent, worst case ~60s per stuck word. | |
| You decide | Claude picks retry count and backoff timing. | |

**User's choice:** 3 retries, 2/4/8s backoff
**Notes:** Standard exponential backoff, consistent with TRAN-03 requirement.

---

## Areas Not Discussed (User Skipped)

- **Batch size & save frequency** — deferred to Claude's discretion
- **Retry exhaustion behavior** — inherits Phase 1 skip-and-log pattern (D-05/D-06)
- **CSV export timing** — deferred to Claude's discretion

## Claude's Discretion

- Batch size for `translate_batch()` calls
- Save frequency (per-word vs. per-batch)
- CSV write timing (once on completion vs. progressive)

## Deferred Ideas

None — discussion stayed within phase scope.
