"""Run a labeled manifest through deterministic rules and rules + vision model."""

from __future__ import annotations

import csv
import json
import statistics
import time
from collections import Counter
from pathlib import Path
from typing import Any

from .rules import inspect_image
from .settings import PROJECT_ROOT, get_vlm_settings
from .vlm import inspect_with_vlm


GOLD_LABELS = {"accept", "reject", "review"}
STATUS_TO_LABEL = {"通过": "accept", "不通过": "reject", "人工复核": "review"}


def _percentile(values: list[int], quantile: float) -> int | None:
    if not values:
        return None
    values = sorted(values)
    index = min(len(values) - 1, max(0, round((len(values) - 1) * quantile)))
    return values[index]


def run_benchmark(
    manifest_path: str | Path,
    *,
    requirement: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    review_seconds: float = 45,
    run_vlm: bool = True,
) -> dict[str, Any]:
    manifest_path = Path(manifest_path).resolve()
    with manifest_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"image", "gold_label", "source", "notes"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("manifest 必须包含列：image,gold_label,source,notes")
        rows = list(reader)
    if not rows:
        raise ValueError("manifest 没有样例行")

    results: list[dict[str, Any]] = []
    rule_ms_values: list[int] = []
    combined_ms_values: list[int] = []
    vlm_ms_values: list[int] = []
    total_started = time.perf_counter()
    for row_number, row in enumerate(rows, start=2):
        label = row["gold_label"].strip().lower()
        if label not in GOLD_LABELS:
            raise ValueError(f"manifest 第 {row_number} 行 gold_label 必须是 {sorted(GOLD_LABELS)}")
        image_path = (manifest_path.parent / row["image"]).resolve()
        expected_category = row.get("expected_category", "").strip()
        row_requirement = row.get("requirement", "").strip()
        if not row_requirement and expected_category:
            common_requirement = requirement or "清晰可辨，且不含文字"
            row_requirement = f"图中主要道具应为“{expected_category}”；{common_requirement}"
        elif not row_requirement:
            row_requirement = requirement or ""
        if not row_requirement:
            raise ValueError(
                f"manifest 第 {row_number} 行缺少 expected_category/requirement，且未提供 --require。"
            )
        rule_started = time.perf_counter()
        inspection = inspect_image(image_path)
        rule_ms = round((time.perf_counter() - rule_started) * 1000)
        rule_ms_values.append(rule_ms)
        rule_status = inspection.status
        if not run_vlm:
            final_status = None
            vlm_result = None
            combined_ms = rule_ms
        elif rule_status == "不通过":
            # Mechanical failures are hard rejects and do not incur a model call.
            final_status = "不通过"
            vlm_result = None
            combined_ms = rule_ms
        else:
            combined_started = time.perf_counter()
            vlm_result = inspect_with_vlm(image_path, row_requirement, model=model, base_url=base_url)
            combined_ms = round((time.perf_counter() - combined_started) * 1000) + rule_ms
            final_status = vlm_result.status
            vlm_ms_values.append(vlm_result.latency_ms)
        combined_ms_values.append(combined_ms)
        results.append({
            "id": row.get("id", ""),
            "image": row["image"],
            "expected_category": expected_category,
            "requirement": row_requirement,
            "source": row["source"],
            "license": row.get("license", "unspecified"),
            "annotation_method": row.get("annotation_method", "unspecified"),
            "notes": row["notes"],
            "gold_label": label,
            "rules": inspection.to_dict(),
            "rules_only_status": rule_status,
            "combined_status": final_status,
            "vlm": vlm_result.to_dict() if vlm_result else None,
            "rules_latency_ms": rule_ms,
            "combined_latency_ms": combined_ms,
        })

    rules_confusion = {gold: {pred: 0 for pred in ("accept", "reject", "review")} for gold in sorted(GOLD_LABELS)}
    combined_confusion = ({gold: {pred: 0 for pred in ("accept", "reject", "review")} for gold in sorted(GOLD_LABELS)}
                          if run_vlm else None)
    for result in results:
        gold = result["gold_label"]
        rules_pred = "accept" if result["rules_only_status"] == "通过" else "reject"
        rules_confusion[gold][rules_pred] += 1
        if run_vlm:
            combined_pred = STATUS_TO_LABEL[result["combined_status"]]
            combined_confusion[gold][combined_pred] += 1

    combined_status_counts = Counter(result["combined_status"] for result in results if result["combined_status"])
    rules_false_accepts = sum(r["gold_label"] == "reject" and r["rules_only_status"] == "通过" for r in results)
    rules_false_rejects = sum(r["gold_label"] == "accept" and r["rules_only_status"] == "不通过" for r in results)
    avg_rule_ms = round(statistics.mean(rule_ms_values), 1)
    total_rule_ms = sum(rule_ms_values)
    total_combined_ms = sum(combined_ms_values)
    vlm_calls = len(vlm_ms_values)
    review_count = combined_status_counts["人工复核"] if run_vlm else None
    avg_combined_ms = round(statistics.mean(combined_ms_values), 1) if run_vlm else None
    combined_false_accepts = (sum(r["gold_label"] == "reject" and r["combined_status"] == "通过" for r in results)
                              if run_vlm else None)
    combined_false_rejects = (sum(r["gold_label"] == "accept" and r["combined_status"] == "不通过" for r in results)
                              if run_vlm else None)

    by_category: dict[str, Any] = {}
    categories = sorted({result["expected_category"] or "unspecified" for result in results})
    for category in categories:
        category_rows = [r for r in results if (r["expected_category"] or "unspecified") == category]
        category_rules_confusion = {
            gold: {pred: 0 for pred in ("accept", "reject", "review")}
            for gold in sorted(GOLD_LABELS)
        }
        category_combined_confusion = ({
            gold: {pred: 0 for pred in ("accept", "reject", "review")}
            for gold in sorted(GOLD_LABELS)
        } if run_vlm else None)
        for row in category_rows:
            gold = row["gold_label"]
            rules_pred = "accept" if row["rules_only_status"] == "通过" else "reject"
            category_rules_confusion[gold][rules_pred] += 1
            if run_vlm:
                category_combined_confusion[gold][STATUS_TO_LABEL[row["combined_status"]]] += 1
        by_category[category] = {
            "sample_count": len(category_rows),
            "labels": dict(Counter(row["gold_label"] for row in category_rows)),
            "rules_only_confusion_gold_by_prediction": category_rules_confusion,
            "rules_plus_vlm_confusion_gold_by_prediction": category_combined_confusion,
            "rules_only_false_accepts_of_rejects": sum(
                row["gold_label"] == "reject" and row["rules_only_status"] == "通过"
                for row in category_rows
            ),
            "rules_plus_vlm_false_accepts_of_rejects": (
                sum(row["gold_label"] == "reject" and row["combined_status"] == "通过"
                    for row in category_rows) if run_vlm else None
            ),
            "rules_only_false_rejects_of_accepts": sum(
                row["gold_label"] == "accept" and row["rules_only_status"] == "不通过"
                for row in category_rows
            ),
            "rules_plus_vlm_false_rejects_of_accepts": (
                sum(row["gold_label"] == "accept" and row["combined_status"] == "不通过"
                    for row in category_rows) if run_vlm else None
            ),
            "rules_plus_vlm_exact_matches": (
                sum(category_combined_confusion[label][label] for label in GOLD_LABELS)
                if run_vlm else None
            ),
        }

    try:
        dataset_reference = manifest_path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        dataset_reference = manifest_path.name
    return {
        "dataset": dataset_reference,
        "evaluation_mode": "rules_plus_vlm" if run_vlm else "rules_only_baseline",
        "requirement": requirement,
        "expected_categories": categories,
        "sample_count": len(results),
        "labels": dict(Counter(result["gold_label"] for result in results)),
        "model": (model or get_vlm_settings().model) if run_vlm else None,
        "metrics": {
            "rules_only_confusion_gold_by_prediction": rules_confusion,
            "rules_plus_vlm_confusion_gold_by_prediction": combined_confusion,
            "rules_only_false_accepts_of_rejects": rules_false_accepts,
            "rules_plus_vlm_false_accepts_of_rejects": combined_false_accepts,
            "rules_only_false_rejects_of_accepts": rules_false_rejects,
            "rules_plus_vlm_false_rejects_of_accepts": combined_false_rejects,
            "rules_only_exact_matches_three_class": sum(
                rules_confusion[label][label] for label in GOLD_LABELS
            ),
            "rules_plus_vlm_exact_matches_three_class": (sum(
                combined_confusion[label][label] for label in GOLD_LABELS
            ) if run_vlm else None),
            "combined_status_counts": dict(combined_status_counts) if run_vlm else None,
            "vlm_calls": vlm_calls,
            "model_manual_reviews": review_count,
            "model_manual_review_rate": round(review_count / len(results), 4) if run_vlm else None,
            "estimated_manual_review_minutes": round(review_count * review_seconds / 60, 2) if run_vlm else None,
            "rules_only_average_latency_ms_per_image": avg_rule_ms,
            "rules_plus_vlm_average_latency_ms_per_image": avg_combined_ms,
            "average_added_latency_ms_per_image": round(avg_combined_ms - avg_rule_ms, 1) if run_vlm else None,
            "total_added_latency_ms": max(0, total_combined_ms - total_rule_ms) if run_vlm else None,
            "vlm_latency_ms_p50": _percentile(vlm_ms_values, 0.50) if run_vlm else None,
            "vlm_latency_ms_p95": _percentile(vlm_ms_values, 0.95) if run_vlm else None,
            "wall_clock_elapsed_ms": round((time.perf_counter() - total_started) * 1000),
            "by_expected_category": by_category,
        },
        "results": results,
        "interpretation": (
            ("这是给定标注集上的规则基线；VLM 尚未运行。" if not run_vlm else "") +
            "这是给定标注集上的结果，不代表生产准确率。`review` 标签按三分类精确匹配统计；"
            "规则基线没有人工复核类别，所以规则的三分类精确匹配会把 review 样本计为不匹配。"
        ),
    }


def save_report(report: dict[str, Any], output_path: str | Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def save_results_csv(report: dict[str, Any], output_path: str | Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["id", "image", "expected_category", "requirement", "gold_label",
              "rules_only_status", "combined_status", "rules_latency_ms",
              "combined_latency_ms", "vlm_reason", "source", "license",
              "annotation_method", "notes"]
    with output_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for result in report["results"]:
            writer.writerow({
                **{key: result.get(key, "") for key in fields},
                "vlm_reason": (result["vlm"] or {}).get(
                    "reason", "VLM 未运行" if report["evaluation_mode"] == "rules_only_baseline" else "规则未通过，跳过 VLM"
                ),
            })
