"""极简工具港 ClearTool Hub - 单日单次低额配额守卫（严控在 5 小时 20% 额度以内）。"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import sys

HUB_DIR = Path(__file__).resolve().parent.parent
LOG_PATH = HUB_DIR / "data" / "run_log.json"


def load_log() -> dict:
    if not LOG_PATH.exists():
        return {"daily_quota_rule": "max 1 run/day", "runs": []}
    return json.loads(LOG_PATH.read_text(encoding="utf-8"))


def save_log(data: dict) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="每日额度守卫")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("check", help="检查今日是否允许执行自动化任务")

    p_rec = sub.add_parser("record", help="记录今日已完成执行")
    p_rec.add_argument("--item", required=True)
    p_rec.add_argument("--kind", required=True)
    p_rec.add_argument("--status", default="ok")
    p_rec.add_argument("--note", default="")

    args = parser.parse_args()
    today = datetime.now().strftime("%Y-%m-%d")
    data = load_log()

    if args.cmd == "check":
        done_today = [r for r in data.get("runs", []) if r.get("date") == today and r.get("status") == "ok"]
        if done_today:
            print(f"[GUARD] 今日 ({today}) 已完成 {len(done_today)} 次自动化产出（{done_today[0].get('item')}），跳过以保护单次 20% 额度上限。")
            sys.exit(2)
        print(f"[OK] 今日 ({today}) 尚未执行，允许产出 1 项原子内容（严控在 5 小时 20% 额度内）。")
        sys.exit(0)
    elif args.cmd == "record":
        entry = {
            "date": today,
            "time": datetime.now().strftime("%H:%M:%S"),
            "item": args.item,
            "kind": args.kind,
            "status": args.status,
            "note": args.note,
        }
        data.setdefault("runs", []).append(entry)
        save_log(data)
        print(f"[OK] 已记录今日配额日志：{entry['date']} {entry['kind']}/{entry['item']}")
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
