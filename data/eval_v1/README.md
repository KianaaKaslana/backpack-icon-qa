# Evaluation set v1

- 50 images across eight backpack-item categories: sword, axe, bow, shield, helmet, potion, herb and gem.
- Files are original local synthetic artwork made only from Pillow drawing primitives by `scripts/create_eval_v1.py`; no third-party image assets are used.
- `manifest.csv` records each expected category, accept/reject/review label, source, asset rights note, annotation method and rationale.
- `annotation_method=author_assigned_from_synthetic_construction` is deliberate: labels follow the known shapes and modifications used by the generator. They were not independently blind-labeled by two people.

This set checks multi-category prompting, hard negatives, text-bearing images, file-rule failures and ambiguous images. It is a reproducible integration/evaluation fixture, not a measure of production accuracy. Replace or supplement it with independently annotated real assets before making deployment claims.
