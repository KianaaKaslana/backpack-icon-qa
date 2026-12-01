# Backpack Item Icon QA

A Python CLI that combines deterministic image-file checks with a vision-language model (VLM) content decision. The benchmark supports multiple target categories per image through the `expected_category` manifest column.

## Acceptance flow

1. Pillow decodes the image and checks actual format, `256×256` dimensions, a fully transparent pixel and a visible pixel.
2. Any file-rule failure is rejected immediately and skips the VLM call.
3. If file rules pass, the VLM receives the image, its expected category and the content requirement. It returns `通过`, `不通过` or `人工复核` with a reason.
4. The benchmark compares rule-only and rule-plus-VLM decisions against manifest labels, including per-category confusion matrices and latency.

Pillow checks file properties; it does not identify the pictured item. The VLM performs the content judgement and may still misclassify images.

## Install

Requires Python 3.10+ and Pillow. The HTTP client uses the Python standard library.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

Run commands from the repository root with `python -m iconqa ...`.

## Persistent VLM configuration

Copy the example if needed and edit `config.local.json`:

```powershell
if (-not (Test-Path config.local.json)) { Copy-Item config.local.json.example config.local.json }
notepad config.local.json
```

Set the relay's key, OpenAI Chat Completions-compatible API root, and vision model name:

```json
{
  "api_key": "your-relay-key",
  "base_url": "https://your-relay.example/v1",
  "model": "your-vision-model"
}
```

`config.local.json` is ignored by Git. Do not commit the real key. Environment variables `OPENAI_API_KEY`, `ICONQA_VLM_BASE_URL` and `ICONQA_VLM_MODEL` can override the local settings temporarily.

## Check one icon

```powershell
python -m iconqa validate data/synthetic30/images/sword_ok_01.png --require "一把剑，且不含文字"
```

`validate` accepts an image path and `--require` content instruction. It also supports `--rules-only`, `--model`, `--base-url` and `--output`. The default one-image requirement is a sword without text; use `--require` to specify another item or condition.

## Multi-category evaluation set

`data/eval_v1/` contains 50 reproducible synthetic images across eight categories: sword, axe, bow, shield, helmet, potion, herb and gem. The set includes clear positives, wrong-category negatives, text-bearing icons, hard file-rule failures and ambiguous examples. `manifest.csv` records each image's target category, label, source, asset-rights note, annotation method and rationale.

The labels are assigned from the known synthetic construction (`author_assigned_from_synthetic_construction`); they have not been independently blind-labeled. This set proves the multi-category pipeline and surfaces obvious error classes, but it is not evidence of real-world accuracy. See [data/eval_v1/README.md](data/eval_v1/README.md) for provenance.

Run the benchmark:

```powershell
python -m iconqa benchmark `
  --manifest data/eval_v1/manifest.csv `
  --require "清晰可辨，且不含文字" `
  --output reports/eval_v1.json `
  --csv reports/eval_v1.csv
```

For each row, the tool combines `expected_category` with this shared requirement. A row-level `requirement` column, if present, overrides the shared requirement. Without either a row category or explicit requirement, the manifest row is rejected as incomplete.

The JSON and CSV reports retain per-image model reasons and latencies. The JSON also contains global and per-category confusion matrices, false accepts/rejects, review volume, VLM call count and P50/P95 latency. Estimated manual-review minutes use `--review-seconds` (default 45 seconds per item); this is an estimate, not timed human work.

The report files `reports/eval_v1.json` and `reports/eval_v1.csv` are intentionally tracked as evaluation evidence. Other generated reports remain ignored.

The completed run's dataset provenance, exact metrics, category breakdown and failure examples are summarized in [reports/eval_v1_summary.md](reports/eval_v1_summary.md).

## Labels and interpretation

- `accept`: image meets its expected category and all content requirements.
- `reject`: a requirement is clearly violated, including hard file-rule failures.
- `review`: the image is too ambiguous for a confident human decision.

Only rule-passing images are sent to the VLM. Rule-only predictions have no review class, so review-labeled samples cannot count as exact three-class matches for that baseline. A small synthetic set is useful for pipeline checks and error discovery; it must not be presented as production accuracy. For a credible real-world evaluation, use licensed/owned game-icon assets and independent blind annotations, then review disagreements before running the model.

## Recreate synthetic data

```powershell
python scripts/create_samples.py
python scripts/create_eval_v1.py
```
