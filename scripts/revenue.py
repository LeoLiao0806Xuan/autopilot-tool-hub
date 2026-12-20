"""LootMath — 老板极简进账看板（只看进账金额与资产增长）。"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path

HUB_DIR = Path(__file__).resolve().parent.parent
LEDGER_PATH = HUB_DIR / "data" / "ledger.json"
MANIFEST_PATH = HUB_DIR / "data" / "build_manifest.json"
RUN_LOG_PATH = HUB_DIR / "data" / "run_log.json"


def load_ledger() -> dict:
    return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))


def save_ledger(data: dict) -> None:
    LEDGER_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_status() -> None:
    data = load_ledger()
    today = datetime.now().strftime("%Y-%m-%d")
    orders = data.get("orders", [])
    withdrawals = data.get("withdrawals", [])

    total_net = sum(float(o["net_amount"]) for o in orders)
    today_net = sum(float(o["net_amount"]) for o in orders if o.get("date") == today)
    withdrawn = sum(float(w["amount"]) for w in withdrawals)
    pending = max(0.0, total_net - withdrawn)

    tools_n, guides_n = 0, 0
    if MANIFEST_PATH.exists():
        m = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        tools_n = m.get("tool_count", 0)
        guides_n = m.get("guide_count", 0)

    runs_n = 0
    if RUN_LOG_PATH.exists():
        rl = json.loads(RUN_LOG_PATH.read_text(encoding="utf-8"))
        runs_n = len(rl.get("runs", []))

    print("=" * 54)
    print(f"  {data.get('project')}")
    print("=" * 54)
    print(f"  今日净进账    : ¥{today_net:.2f} / 目标 ¥{data.get('target_daily', 100):.0f}")
    print(f"  累计净进账    : ¥{total_net:.2f}")
    print(f"  已提现至招行  : ¥{withdrawn:.2f}")
    print(f"  当前待提现余额: ¥{pending:.2f} → {data.get('payout_account', '招商银行储蓄卡')}")
    print(f"  站点总资产    : {tools_n} 款在线微工具 + {guides_n} 篇 SEO 指南（自动运行 {runs_n} 次）")
    print("=" * 54)


def main() -> None:
    parser = argparse.ArgumentParser(description="LootMath 进账看板")
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("status")

    p_add = sub.add_parser("add")
    p_add.add_argument("--source", required=True, help="如 adsense / server_affiliate / deals_affiliate")
    p_add.add_argument("--amount", type=float, required=True, help="净到手金额(元)")
    p_add.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    p_add.add_argument("--note", default="")

    p_wd = sub.add_parser("withdraw")
    p_wd.add_argument("--amount", type=float, required=True)
    p_wd.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    p_wd.add_argument("--note", default="提现至招商银行")

    args = parser.parse_args()
    if args.cmd == "add":
        d = load_ledger()
        d["orders"].append({"date": args.date, "source": args.source, "net_amount": round(args.amount, 2), "note": args.note})
        save_ledger(d)
    elif args.cmd == "withdraw":
        d = load_ledger()
        d["withdrawals"].append({"date": args.date, "amount": round(args.amount, 2), "note": args.note})
        save_ledger(d)
    cmd_status()


if __name__ == "__main__":
    main()
