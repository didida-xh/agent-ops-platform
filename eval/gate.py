"""发布门禁：读取最近一次评测报告并判定是否允许发布。

用法：
    python -m eval.gate                 # 读 reports/ 下最新报告
    python -m eval.gate --report PATH   # 指定报告
    python -m eval.gate --min-pass 0.9  # 调整阈值
    python -m eval.gate --report PATH --min-pass 1.0  # 阈值过高时用于演练阻断

退出码：0 放行，1 阻断。
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "reports"
DATASET = ROOT / "eval" / "dataset.jsonl"

DEFAULT_MIN_PASS = 0.8
DEFAULT_MAX_PARAM_ERROR = 0.03

# 依赖外部天气接口的用例不进门槛：接口抖动会造成偶发红灯
EXCLUDED_TOOLS = {"get_weather"}


def latest_report():
    files = sorted(REPORT_DIR.glob("report_*.json"))
    return files[-1] if files else None


def excluded_ids():
    ids = set()
    with open(DATASET, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            case = json.loads(line)
            if EXCLUDED_TOOLS & set(case.get("expected_tools", [])):
                ids.add(case["id"])
    return ids


def gate_subset(results):
    skip = excluded_ids()
    kept = [r for r in results if r["id"] not in skip]
    passed = sum(1 for r in kept if r["passed"])
    return {
        "total": len(kept),
        "passed": passed,
        "rate": round(passed / len(kept), 4) if kept else None,
        "excluded": len(results) - len(kept),
    }


def check(summary, subset, min_pass=DEFAULT_MIN_PASS, max_param=DEFAULT_MAX_PARAM_ERROR):
    problems = []

    rate = subset.get("rate")
    if rate is None or rate < min_pass:
        problems.append(
            "门禁子集成功率 %s 低于阈值 %.0f%%（%d/%d，已排除 %d 条天气用例）"
            % (rate, min_pass * 100, subset.get("passed", 0), subset.get("total", 0),
               subset.get("excluded", 0))
        )

    loop_rate = summary.get("loop_rate")
    if loop_rate:
        problems.append(
            "死循环率 %s 不为 0（%d 个会话）"
            % (loop_rate, summary.get("loop_cases", 0))
        )

    param_rate = summary.get("param_error_rate")
    if param_rate is not None and param_rate > max_param:
        problems.append(
            "参数错误率 %s 高于阈值 %.0f%%" % (param_rate, max_param * 100)
        )

    return problems


def main():
    parser = argparse.ArgumentParser(description="发布门禁")
    parser.add_argument("--report", help="报告路径，默认取最新")
    parser.add_argument("--min-pass", type=float, default=DEFAULT_MIN_PASS)
    parser.add_argument("--max-param-error", type=float, default=DEFAULT_MAX_PARAM_ERROR)
    args = parser.parse_args()

    path = Path(args.report) if args.report else latest_report()
    if path is None or not path.exists():
        print("未找到评测报告，先运行 python -m eval.runner")
        sys.exit(1)

    report = json.loads(path.read_text(encoding="utf-8"))
    summary = report["summary"]
    subset = gate_subset(report["results"])
    problems = check(summary, subset, args.min_pass, args.max_param_error)

    print("报告: %s（run_id=%s）" % (path.name, report.get("run_id")))
    print("门禁子集 %d/%d（%.1f%%，排除 %d 条天气用例）  全量通过率 %.1f%%  死循环 %s  参数错误率 %s"
          % (subset["passed"], subset["total"], (subset["rate"] or 0) * 100,
             subset["excluded"], summary["pass_rate"] * 100,
             summary.get("loop_rate"), summary.get("param_error_rate")))

    if problems:
        print("门禁阻断：")
        for item in problems:
            print("  !! " + item)
        sys.exit(1)

    print("门禁通过")


if __name__ == "__main__":
    main()
