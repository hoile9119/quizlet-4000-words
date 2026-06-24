---
quick_id: 260624-dzv
description: Fix words.csv translations using POS and definition, concise 2-3 word Vietnamese
date: 2026-06-24
status: complete
---

# Quick Task 260624-dzv — Summary

## What changed

Regenerated the `translation` column of `data/words.csv` for all 600 words.
The previous values came from an offline-dictionary / googletrans pipeline that
translated each headword in isolation, producing wrong-sense, wrong-POS, and
verbose results.

Each word was re-translated using its **POS + English definition** as
disambiguating context (work the offline dictionary could not do), fanned out
across 10 parallel translation agents (60 words each) and reassembled.

## Results

- **599 / 600** translations changed (1 already matched).
- **Sense corrected** for the headline failures, e.g.:
  | word | pos | before | after |
  |------|-----|--------|-------|
  | hide | verb | Da người (animal skin) | ẩn nấp |
  | pet | noun | Cơn giận (fit of temper) | thú cưng |
  | safe | adj | Tủ sắt, két bạc (a vault) | an toàn |
  | pleased | adj | Quá khứ ... của please | hài lòng |
  | follow | verb | Cú đánh theo (bi-a) | đi theo |
  | lot | noun | Thăm, việc rút thăm | số lượng lớn |
- **Concise:** 589/600 (98%) are ≤3 Vietnamese words (48× 1-word, 477× 2-word,
  64× 3-word). The 11 longer ones are natural phrases (e.g. `alien` → "sinh vật
  ngoài hành tinh", `somehow` → "bằng cách nào đó").

## Integrity checks

- `wc -l data/words.csv` = 601 (header + 600 rows). ✓
- `word`, `image_path`, `pos`, `definition` columns byte-identical to prior
  HEAD (0 diffs) — only `translation` was touched. ✓
- Every translation non-empty; 600 unique words all matched. ✓

## Notes

- Fix applied to `data/words.csv` only — the actual data artifact. `data/words.json`
  (referenced by `translator.py`/`uploader.py`) does not exist in the repo, so the
  CSV is the source of truth consumed downstream.
- `translator.py` was **not** modified. Re-running it would regenerate the old
  bad values; if the dictionary pipeline is ever re-run, port these corrections
  back or replace its lookup with contextual translation.
