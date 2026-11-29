"""灰度配置与分组

用法：
    python -m app.rollout --show
    python -m app.rollout --percent 20
    python -m app.rollout --rollback
"""

import argparse
import hashlib

from app.db import connect, ensure_schema

def get_percent(conn):
    row = conn.execute("SELECT percent FROM rollout_config WHERE id = 1").fetchone()
    return row[0] if row else 0

def set_percent(conn, percent):
    if not 0 <= percent <= 100:
        raise ValueError("percent 必须在 0~100 之间")
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE rollout_config SET percent = %s, updated_at = now() WHERE id = 1",
            (percent,),
        )
    conn.commit()

def assign_group(session_id, percent):
    """按 session_id 稳定哈希分配到 v1 / v2。"""
    if percent <= 0:
        return "v1"
    if percent >= 100:
        return "v2"
    bucket = int(hashlib.sha256(session_id.encode("utf-8")).hexdigest(), 16) % 100
    return "v2" if bucket < percent else "v1"

def main():
    parser = argparse.ArgumentParser(description="灰度配置")
    parser.add_argument("--percent", type=int, help="v2 流量百分比 0~100")
    parser.add_argument("--rollback", action="store_true", help="回滚：v2 流量归零")
    parser.add_argument("--show", action="store_true", help="查看当前配置")
    args = parser.parse_args()

    conn = connect()
    try:
        ensure_schema(conn)
        before = get_percent(conn)

        if args.rollback:
            set_percent(conn, 0)
        elif args.percent is not None:
            set_percent(conn, args.percent)

        after = get_percent(conn)
        print("rollout percent: %d -> %d" % (before, after))
    finally:
        conn.close()

if __name__ == "__main__":
    main()