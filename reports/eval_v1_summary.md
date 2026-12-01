# Multi-category icon VLM evaluation — eval_v1

**Run date:** 2026-12-01

**Model:** `gpt-6.2-sol` through the configured OpenAI-compatible relay
**Requirement:** the main item must match the row's `expected_category`, be clearly identifiable, and contain no text. PNG/256×256/transparency are checked by Pillow before the VLM call.

## Dataset and annotation

- 50 original synthetic icons across sword, axe, bow, shield, helmet, potion, herb and gem.
- Source: locally generated with Pillow drawing primitives by `scripts/create_eval_v1.py`; no third-party images are included.
- Labels: 32 `accept`, 15 `reject`, 3 `review`.
- `annotation_method`: `author_assigned_from_synthetic_construction`. Labels follow the known generated shapes and modifications; they were not independently blind-labeled by two annotators.

## Results

| Measure | Rules only | Rules + VLM |
|---|---:|---:|
| Exact three-class matches | 36/50 (72%) | 47/50 (94%) |
| Rejects incorrectly passed | 11/15 | 0/15 |
| Accepts incorrectly rejected | 0/32 | 0/32 |
| Gold review cases predicted as review | Not available in rules | 0/3 |
| Predicted manual-review rate | Not available in rules | 0/50 (0%) |

Four images failed hard file checks and were rejected without a VLM call; the model was called 46 times. All 3 gold `review` samples were instead labeled `不通过`, so the 94% exact-match result hides a consistent review-routing failure. Their ids are `sword_ambiguous_blur`, `potion_ambiguous_blur` and `gem_ambiguous_blur`. Reasons say the images are too blurry or not clearly identifiable, but the model selected rejection rather than human review.

| Expected category | Exact matches |
|---|---:|
| Sword | 6/7 |
| Axe | 5/5 |
| Bow | 6/6 |
| Shield | 6/6 |
| Helmet | 6/6 |
| Potion | 6/7 |
| Herb | 6/6 |
| Gem | 6/7 |

Rules-only latency averaged 2.6 ms per image. Rules + VLM averaged 2603.1 ms per image, adding 2600.5 ms on average. VLM latency was 2766 ms P50 and 3511 ms P95; total measured added time was 130.0 seconds. The estimated review time is zero because the model returned no `人工复核` decisions, even though the three gold labels expect review.

## Interpretation and limits

The run demonstrates that per-row category prompting and report generation work across eight categories. On this generated set, VLM fixed the 11 semantic false accepts from the rules-only baseline, while missing all three intentionally ambiguous cases by routing them to rejection. This is a failure example worth addressing in a follow-up prompt/model comparison.

These icons and labels are synthetic and author-assigned from the construction recipe, not independently human-labeled production assets. The results are useful for integration checks and error discovery only; they are not a reliable estimate of production accuracy. Repeat with licensed/owned real icons and blind annotations before making deployment claims.

Raw per-image results, reasons, rule findings, and latency measurements are in [`eval_v1.json`](eval_v1.json) and [`eval_v1.csv`](eval_v1.csv).
