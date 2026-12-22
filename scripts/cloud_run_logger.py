"""LootMath — Cloud Run Logger & 3-Strike Consecutive Failure Circuit Breaker.

Maintains data/run_log.json in the repository so every cloud GitHub Actions
execution is auditable, and pauses automatic content generation if 3
consecutive runs fail (preventing blind retry loops).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

HUB_DIR = Path(__file__).resolve().parent.parent
LOG_PATH = HUB_DIR / "data" / "run_log.json"
CST = timezone(timedelta(hours=8))


def load_log() -> dict:
    if LOG_PATH.exists():
        try:
            data = json.loads(LOG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("runs"), list):
                return data
        except Exception:
            pass
    return {
        "daily_quota_rule": "max 1 AI automation run per calendar day (Asia/Shanghai), strictly 1 atomic item per run",
        "runs": [],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-breaker", action="store_true", help="Exit 2 if last 3 consecutive runs failed")
    parser.add_argument("--already-done-today", action="store_true", help="Print 'true' if cloud_daily succeeded today (Asia/Shanghai), else 'false'")
    parser.add_argument("--kind", default="cloud_daily")
    parser.add_argument("--item", default="radar+qa+probe")
    parser.add_argument("--status", default="ok", choices=("ok", "failed", "skipped"))
    parser.add_argument("--note", default="")
    args = parser.parse_args()

    data = load_log()
    runs = data["runs"]
    today_str = datetime.now(CST).strftime("%Y-%m-%d")

    if args.already_done_today:
        daily_ok = any(
            r.get("date") == today_str and r.get("kind") == "cloud_daily" and r.get("status") == "ok"
            for r in runs
        )
        ai_degraded = any(
            r.get("date") == today_str and r.get("kind") == "cloud_ai" and r.get("status") == "degraded_ai_unavailable"
            for r in runs
        )
        ai_succeeded_after = any(
            r.get("date") == today_str and r.get("kind") == "cloud_ai" and r.get("status") in ("ok", "skipped_empty_queue", "skipped_maintenance")
            for r in runs
        )
        # If morning run degraded due to transient free-LLM quota and hasn't succeeded yet, allow afternoon backup window to retry AI!
        done = daily_ok and (not ai_degraded or ai_succeeded_after)
        print("true" if done else "false")
        return

    if args.check_breaker:
        recent = runs[-3:]
        if len(recent) == 3 and all(r.get("status") == "failed" for r in recent):
            print("[BREAKER] Last 3 consecutive runs failed — pausing autopilot until owner reviews.")
            sys.exit(2)
        print(f"[OK] Circuit breaker healthy (total logged runs: {len(runs)})")
        return

    now = datetime.now(CST)
    today_now = now.strftime("%Y-%m-%d")
    effective_status = args.status
    # If cloud_daily is logging 'ok' but today's cloud_ai degraded without succeeding, mark cloud_daily 'skipped'
    # so Cloudflare Worker's checkDailyStatus() automatically retries on the next cron window!
    if args.kind == "cloud_daily" and args.status == "ok":
        ai_deg = any(r.get("date") == today_now and r.get("kind") == "cloud_ai" and r.get("status") == "degraded_ai_unavailable" for r in runs)
        ai_ok = any(r.get("date") == today_now and r.get("kind") == "cloud_ai" and r.get("status") in ("ok", "skipped_empty_queue", "skipped_maintenance") for r in runs)
        if ai_deg and not ai_ok:
            effective_status = "skipped"
    entry = {
        "date": today_now,
        "timestamp": now.strftime("%Y-%m-%d %H:%M:%S+08:00"),
        "kind": args.kind,
        "item": args.item,
        "status": effective_status,
    }
    if args.note:
        entry["note"] = args.note[:240]

    runs.append(entry)
    data["runs"] = runs[-90:]
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Logged run to data/run_log.json: {entry['date']} {entry['kind']}/{entry['item']} ({entry['status']})")


if __name__ == "__main__":
    main()
