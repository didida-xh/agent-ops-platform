"""生成静态看板：读 reports/*.json，输出 docs/dashboard.html。

用法：
    python -m eval.dashboard
"""

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "reports"
OUTPUT = ROOT / "docs" / "dashboard.html"

TARGETS = {
    "pass_rate": "≥ 80%",
    "avg_tool_calls": "≤ 8",
    "param_error_rate": "≤ 3%",
    "recovery_rate": "≥ 60%",
    "loop_rate": "= 0",
}


def load_reports():
    reports = []
    for path in sorted(REPORT_DIR.glob("report_*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        data["_file"] = path.name
        reports.append(data)
    return reports


def pct(value):
    return "—" if value is None else "%.1f%%" % (value * 100)


def sparkline(values, width=560, height=120):
    if not values:
        return ""
    pad = 16
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    step = (width - pad * 2) / max(len(values) - 1, 1)
    points = []
    for i, value in enumerate(values):
        x = pad + i * step
        y = height - pad - (value - lo) / span * (height - pad * 2)
        points.append("%.1f,%.1f" % (x, y))
    circles = "".join(
        '<circle cx="%s" cy="%s" r="3.5" fill="#38bdf8"/>' % (p.split(",")[0], p.split(",")[1])
        for p in points
    )
    return (
        '<svg viewBox="0 0 %d %d" class="spark">'
        '<polyline fill="none" stroke="#38bdf8" stroke-width="2" points="%s"/>'
        "%s</svg>" % (width, height, " ".join(points), circles)
    )


def level_bars(by_level):
    rows = []
    for level in ("easy", "medium", "hard"):
        stat = by_level.get(level)
        if not stat:
            continue
        width = stat["rate"] * 100
        rows.append(
            '<div class="bar-row"><span class="bar-label">%s</span>'
            '<div class="bar"><div class="bar-fill" style="width:%.1f%%"></div></div>'
            '<span class="bar-value">%d/%d</span></div>'
            % (level, width, stat["passed"], stat["total"])
        )
    return "".join(rows)


def failure_rows(failures):
    if not failures:
        return '<tr><td colspan="4" class="muted">本次没有失败用例</td></tr>'
    rows = []
    for item in failures:
        rows.append(
            "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
            % (
                html.escape(item["id"]),
                html.escape(item["level"]),
                html.escape(", ".join(item.get("tool_chain") or []) or "—"),
                html.escape(item["reason"]),
            )
        )
    return "".join(rows)


def card(label, value, target, ok):
    state = "ok" if ok else "bad"
    return (
        '<div class="card"><div class="card-label">%s</div>'
        '<div class="card-value %s">%s</div>'
        '<div class="card-target">目标 %s</div></div>'
        % (label, state, value, target)
    )


def build(reports):
    latest = reports[-1]
    summary = latest["summary"]
    history = [r["summary"]["pass_rate"] for r in reports]

    ok_param = summary["param_error_rate"] is None or summary["param_error_rate"] <= 0.03
    ok_recovery = summary["recovery_rate"] is None or summary["recovery_rate"] >= 0.6

    cards = "".join([
        card("通过率", pct(summary["pass_rate"]), TARGETS["pass_rate"],
             summary["pass_rate"] >= 0.8),
        card("平均工具轮次", "%.2f" % summary["avg_tool_calls"], TARGETS["avg_tool_calls"],
             summary["avg_tool_calls"] <= 8),
        card("参数错误率", pct(summary["param_error_rate"]), TARGETS["param_error_rate"],
             ok_param),
        card("失败恢复率", pct(summary["recovery_rate"]), TARGETS["recovery_rate"],
             ok_recovery),
        card("死循环率", pct(summary["loop_rate"]), TARGETS["loop_rate"],
             not summary["loop_rate"]),
    ])

    trend_labels = " · ".join(r["run_id"] for r in reports)
    blocked = summary.get("blocked_calls", 0)

    template = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>生产级 Agent 服务 · 评测看板</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin: 0; padding: 40px 24px 64px; background: #0b1220; color: #e2e8f0;
         font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif; }
  .wrap { max-width: 1080px; margin: 0 auto; }
  h1 { font-size: 26px; margin: 0 0 6px; letter-spacing: .5px; }
  .sub { color: #94a3b8; font-size: 13px; margin-bottom: 28px; }
  .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 14px; }
  .card { background: #111c30; border: 1px solid #1e293b; border-radius: 12px; padding: 16px; }
  .card-label { color: #94a3b8; font-size: 12px; margin-bottom: 8px; }
  .card-value { font-size: 26px; font-weight: 600; font-variant-numeric: tabular-nums; }
  .card-value.ok { color: #34d399; }
  .card-value.bad { color: #f87171; }
  .card-target { color: #64748b; font-size: 12px; margin-top: 6px; }
  section { margin-top: 36px; }
  h2 { font-size: 15px; color: #cbd5e1; font-weight: 600; margin: 0 0 14px; }
  .panel { background: #111c30; border: 1px solid #1e293b; border-radius: 12px; padding: 18px; }
  .bar-row { display: flex; align-items: center; gap: 12px; margin: 10px 0; }
  .bar-label { width: 64px; color: #94a3b8; font-size: 13px; }
  .bar { flex: 1; height: 8px; background: #1e293b; border-radius: 99px; overflow: hidden; }
  .bar-fill { height: 100%; background: linear-gradient(90deg, #0ea5e9, #38bdf8); }
  .bar-value { width: 64px; text-align: right; font-size: 13px; color: #cbd5e1; font-variant-numeric: tabular-nums; }
  .spark { width: 100%; height: 120px; }
  .trend-note { color: #64748b; font-size: 12px; margin-top: 8px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid #1e293b; }
  th { color: #94a3b8; font-weight: 500; }
  .muted { color: #64748b; }
  .foot { margin-top: 36px; color: #64748b; font-size: 12px; line-height: 1.9; }
  code { background: #0f172a; border: 1px solid #1e293b; border-radius: 5px;
         padding: 1px 6px; font-size: 12px; color: #7dd3fc; }
</style>
</head>
<body>
<div class="wrap">
  <h1>生产级 Agent 服务 · 评测看板</h1>
  <div class="sub">run_id [[RUN_ID]] · 共 [[TOTAL]] 条用例 · 拦截 [[BLOCKED]] 次重复调用 · 报告 [[FILE]]</div>

  <div class="cards">[[CARDS]]</div>

  <section>
    <h2>分难度通过率</h2>
    <div class="panel">[[BARS]]</div>
  </section>

  <section>
    <h2>历史趋势</h2>
    <div class="panel">
      [[SPARK]]
      <div class="trend-note">[[TREND_LABELS]]（通过率 [[TREND_RANGE]]）</div>
    </div>
  </section>

  <section>
    <h2>失败明细</h2>
    <div class="panel">
      <table>
        <thead><tr><th>ID</th><th>难度</th><th>工具链</th><th>原因</th></tr></thead>
        <tbody>[[FAILURES]]</tbody>
      </table>
    </div>
  </section>

  <div class="foot">
    复现：<code>bash scripts/check.sh</code>　回放：<code>python -m app.replay &lt;session_id&gt;</code><br>
    数据来源：reports/*.json，由 <code>eval.dashboard</code> 生成。
  </div>
</div>
</body>
</html>
"""

    values = {
        "RUN_ID": latest["run_id"],
        "TOTAL": summary["total"],
        "BLOCKED": blocked,
        "FILE": latest["_file"],
        "CARDS": cards,
        "BARS": level_bars(summary["by_level"]),
        "SPARK": sparkline(history),
        "TREND_LABELS": trend_labels,
        "TREND_RANGE": "%.1f%% ~ %.1f%%" % (min(history) * 100, max(history) * 100),
        "FAILURES": failure_rows(summary["failures"]),
    }
    for key, value in values.items():
        template = template.replace("[[%s]]" % key, str(value))
    return template


def main():
    reports = load_reports()
    if not reports:
        print("没有报告，先运行 python -m eval.runner")
        return
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(build(reports), encoding="utf-8")
    print("已生成 %s" % OUTPUT)


if __name__ == "__main__":
    main()
