---
quick_id: 260624-dzv
description: Fix words.csv translations using POS and definition, concise 2-3 word Vietnamese
date: 2026-06-24
status: in-progress
---

# Quick Task 260624-dzv: Fix words.csv Vietnamese translations

## Problem

`data/words.csv` (600 rows) was populated by an offline dictionary / googletrans
pipeline that translated each headword in isolation. Two recurring defects:

1. **Wrong sense / wrong POS.** The translator could not disambiguate, so it
   picked the first or archaic gloss regardless of the word's actual meaning in
   context. Examples:
   - `hide` (verb, "not let others see you") → "Da người" (animal skin)
   - `pet` (noun, "an animal that lives with people") → "Cơn giận" (fit of temper)
   - `safe` (adj) → "Tủ sắt, két bạc" (a vault — wrong POS)
   - `pleased` (adj) → "Quá khứ và phân từ quá khứ của please" (grammar note)
   - `follow` (verb) → "Cú đánh theo (bi-a)" (billiards term)
2. **Verbose.** Many cells stack 4-7 comma-separated synonyms, unsuitable for a
   flashcard back.

## Approach

Re-translate the `translation` column using each word's **POS + English
definition** as disambiguating context — work an LLM does well and the offline
dictionary could not. Fan out across 10 parallel translation agents (60 words
each), then reassemble.

## Tasks

1. **Translate** — 10 parallel agents read `data/.translate_work/in_NN.tsv`
   (word, pos, definition) and write `out_NN.tsv` (word → concise Vietnamese,
   sense- and POS-correct, 2-3 words in most cases).
2. **Reassemble** — rebuild `data/words.csv` preserving `word`, `image_path`,
   `pos`, `definition`; replace only `translation`. Verify 600 rows, every
   translation non-empty, word column unchanged.
3. **Cleanup** — remove `data/.translate_work/`, commit.

## Verify

- `wc -l data/words.csv` == 601 (header + 600)
- Every row has a non-empty Vietnamese translation
- Spot-check the known-bad words above now carry the correct sense
- `word`, `image_path`, `pos`, `definition` columns byte-identical to before
