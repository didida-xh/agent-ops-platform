#!/usr/bin/env bash
# 本地发布门禁：跑全量评测并判定，失败返回非 0。
set -e

cd "$(dirname "$0")/.."

PY="${PY:-../纯原生单智能体（ReAct 循环）工具调用/.venv/bin/python}"

echo "== 运行评测 =="
"$PY" -m eval.runner

echo "== 门禁判定 =="
"$PY" -m eval.gate
