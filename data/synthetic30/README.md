# Synthetic 30-image sample set

All PNGs in `images/` are generated locally by `scripts/create_samples.py` from Pillow drawing primitives. No external artwork or user assets are included. `manifest.csv` records the expected label, provenance, label-generation method and a per-image rationale.

Labels were assigned from the generator's known construction (for example, axe primitives are labeled `reject`). They have not been independently blind-reviewed by human annotators. Treat this as a pipeline smoke-test and rule-baseline fixture, not as evidence of real-world VLM accuracy. Replace or supplement these samples with independently labeled production-like assets before making model-quality decisions.
