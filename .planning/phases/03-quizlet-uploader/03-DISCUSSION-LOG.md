# Phase 3: Quizlet Uploader - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-21
**Phase:** 3-Quizlet-Uploader
**Areas discussed:** Quizlet Plus / images, Card creation approach, Resume tracking, Existing set handling

---

## Quizlet Plus / Images

| Option | Description | Selected |
|--------|-------------|----------|
| Yes, I have Plus | Image upload should work — proceed with full image automation. | ✓ |
| No / not sure | Image upload is gated on Plus. Need fallback or verify first. | |
| I'll check before planning | Defer — assume images work, verify before executing. | |

**User's choice:** Yes, I have Plus

---

| Option | Description | Selected |
|--------|-------------|----------|
| Skip that card's image, log it, continue | Same skip-and-log as Phases 1 & 2. Card still created with term + definition. End-of-run summary lists missing images. | ✓ |
| Abort the whole run | Stop on first image failure. | |

**User's choice:** Skip that card's image, log it, continue

---

## Card Creation Approach

| Option | Description | Selected |
|--------|-------------|----------|
| Import from text, then add images | Use Quizlet's Import feature: paste all 600 pairs at once. Then second pass uploads images one by one. | ✓ |
| Automate the form field-by-field | Playwright clicks + Add Card, types term, tabs to definition — 600 times. | |

**User's choice:** Import from text, then add images

---

| Option | Description | Selected |
|--------|-------------|----------|
| Open each card in the set editor one at a time | Iterate card list in editor, click image area, use page.expect_file_chooser() to attach file. | ✓ |
| You decide | Let planner/executor figure out navigation. | |

**User's choice:** Open each card in the set editor one at a time

---

| Option | Description | Selected |
|--------|-------------|----------|
| Single script, two phases in sequence | uploader.py runs import pass then image pass in the same Playwright session. | ✓ |
| Two separate scripts | import.py and image_upload.py run independently. | |

**User's choice:** Single script, two phases in sequence

---

## Resume Tracking

| Option | Description | Selected |
|--------|-------------|----------|
| Add uploaded_image: true field to words.json | Follows established field-presence pattern from Phases 1 & 2. | ✓ |
| Separate data/upload_progress.json | Dedicated file tracking upload state. | |

**User's choice:** Add uploaded_image: true field to words.json

---

| Option | Description | Selected |
|--------|-------------|----------|
| Yes — only image pass needs per-card resume | Import pass is atomic (one paste). Only image pass tracks uploaded_image: true. | ✓ |
| Both passes need resume tracking | Add state for import pass too. | |

**User's choice:** Yes — only image pass needs per-card resume

---

## Existing Set Handling

| Option | Description | Selected |
|--------|-------------|----------|
| Detect it and resume image pass | If set already exists, skip import pass, go to image upload pass. | ✓ |
| Delete and recreate | Always start fresh — delete any existing set, re-import all 600. | |
| Error and stop | If set exists, print error and exit. | |

**User's choice:** Detect it and resume image pass

---

| Option | Description | Selected |
|--------|-------------|----------|
| Search Quizlet for the set name via Playwright | After login, navigate to user's sets page, look for exact name match. | ✓ |
| Store the set URL in a local file after creation | Write URL to data/quizlet_set.json after creation; check on resume. | |

**User's choice:** Search Quizlet for the set name via Playwright

---

## Claude's Discretion

None — user made explicit choices for all presented options.

## Deferred Ideas

- English definition on Quizlet cards — available in words.json but Out of Scope for v1 per REQUIREMENTS.md.
- IPA pronunciation on cards — Out of Scope for v1.
- Books 2–6 — out of scope for this milestone.
