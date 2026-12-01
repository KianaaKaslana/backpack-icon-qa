"""Command-line interface for icon acceptance checks."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .benchmark import run_benchmark, save_report, save_results_csv
from .rules import inspect_image
from .settings import get_vlm_settings
from .vlm import inspect_with_vlm


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="iconqa", description="背包道具图标的规则 + VLM 验收工具")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="验收一张图片")
    validate.add_argument("image", type=Path)
    validate.add_argument("--require", default="一把剑，且图中不含文字", help="交给 VLM 的内容验收要求")
    validate.add_argument("--rules-only", action="store_true", help="只运行 Pillow 规则，不调用 VLM")
    validate.add_argument("--model", default=None, help="覆盖 ICONQA_VLM_MODEL")
    validate.add_argument("--base-url", default=None, help="覆盖 ICONQA_VLM_BASE_URL")
    validate.add_argument("--output", type=Path, help="将完整 JSON 结果写入文件")

    benchmark = commands.add_parser("benchmark", help="在带人工标注的 CSV manifest 上对比规则与规则+VLM")
    benchmark.add_argument("--manifest", required=True, type=Path)
    benchmark.add_argument(
        "--require", default=None,
        help="所有样例的共用内容要求；expected_category 会自动作为每张图的目标类别",
    )
    benchmark.add_argument("--model", default=None)
    benchmark.add_argument("--base-url", default=None)
    benchmark.add_argument("--review-seconds", type=float, default=45,
                           help="估算每张人工复核所需秒数，仅用于估算工时")
    benchmark.add_argument("--rules-only", action="store_true",
                           help="只生成规则基线报告；不调用 VLM，也不需要 API 密钥")
    benchmark.add_argument("--output", type=Path, default=Path("reports/benchmark.json"))
    benchmark.add_argument("--csv", type=Path, default=Path("reports/benchmark.csv"))
    return parser


def _json_print(data: dict) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _validate(args: argparse.Namespace) -> int:
    inspection = inspect_image(args.image)
    result = {"image": inspection.to_dict(), "requirement": args.require,
              "vlm": None, "final_status": inspection.status}
    if inspection.status == "通过":
        if args.rules_only:
            result["final_status"] = "人工复核"
            result["next_step"] = "规则通过；未运行语义模型，因此内容要求尚未验收。"
        elif not get_vlm_settings().api_key:
            result["final_status"] = "人工复核"
            result["next_step"] = "规则通过；未配置 VLM 密钥，内容要求尚未验收。请填写 config.local.json 的 api_key。"
        else:
            vlm = inspect_with_vlm(args.image, args.require, model=args.model, base_url=args.base_url)
            result["vlm"] = vlm.to_dict()
            result["final_status"] = vlm.status
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    _json_print(result)
    return 0 if result["final_status"] == "通过" else 1


def _benchmark(args: argparse.Namespace) -> int:
    if not args.rules_only and not get_vlm_settings().api_key:
        print("错误：benchmark 对比需要配置 VLM 密钥（config.local.json 的 api_key 或 OPENAI_API_KEY）。", file=sys.stderr)
        print("先检查规则可运行：python -m iconqa validate <图片路径> --rules-only", file=sys.stderr)
        return 2
    report = run_benchmark(args.manifest, requirement=args.require, model=args.model,
                           base_url=args.base_url, review_seconds=args.review_seconds,
                           run_vlm=not args.rules_only)
    save_report(report, args.output)
    save_results_csv(report, args.csv)
    print(json.dumps({"summary": report["metrics"], "json_report": str(args.output),
                      "csv_report": str(args.csv)}, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    args = _parser().parse_args()
    try:
        if args.command == "validate":
            return _validate(args)
        if args.command == "benchmark":
            return _benchmark(args)
        return 2
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
