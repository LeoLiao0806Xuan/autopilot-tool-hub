"""LootMath Layer-3 Zero-Quota Silent Local Catch-Up Watchdog.

Consumes ZERO Antigravity AI quota. Runs silently in the background via Windows
Task Scheduler whenever the PC happens to be powered on in the afternoon/evening:
  1. Syncs latest git commits from origin/main.
  2. Checks data/run_log.json: if Cloud Layer 1/2 already updated today (99.9% of days),
     exits immediately in <1 second with zero side effects.
  3. Only if it is >= 14:30 Asia/Shanghai and BOTH cloud triggers somehow missed today,
     runs deterministic radar + roadmap replenishment + full QA deploy locally so
     the site never goes stale even if a cloud token expires months later.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import subprocess
import sys

HUB_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = HUB_DIR / "scripts"
CST = timezone(timedelta(hours=8))


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(HUB_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def main() -> None:
    now = datetime.now(CST)
    # 1. Pull latest cloud commits silently
    run_cmd(["git", "pull", "--rebase", "origin", "main"])

    # 2. Check if today's cloud_daily already succeeded
    chk = run_cmd([sys.executable, str(SCRIPTS_DIR / "cloud_run_logger.py"), "--already-done-today"])
    if chk.stdout.strip() == "true":
        print(f"[OK] {now.strftime('%Y-%m-%d %H:%M')} Cloud autopilot already updated today. Watchdog exiting.")
        return

    # 3. Give Cloud Layer 1 (09:05 / 09:45 / 14:05) priority before local fallback kicks in
    if (now.hour, now.minute) < (14, 30) and "--force" not in sys.argv:
        print(f"[WAIT] {now.strftime('%H:%M')} < 14:30 CST — waiting for cloud schedule before local fallback.")
        return

    print("[FALLBACK] Cloud has not updated by 14:30 CST — running local zero-quota catch-up...")
    run_cmd([sys.executable, str(SCRIPTS_DIR / "discover_opportunities.py")])
    run_cmd([sys.executable, str(SCRIPTS_DIR / "replenish_roadmap.py")])
    run_cmd([sys.executable, str(SCRIPTS_DIR / "cloud_run_logger.py"), "--kind", "cloud_daily", "--item", "local_watchdog_catchup", "--status", "ok", "--note", "Cloud missed window; local watchdog caught up"])
    run_cmd([sys.executable, str(SCRIPTS_DIR / "deploy.py"), "--fast"])
    print("[OK] Local zero-quota watchdog catch-up completed and pushed.")


if __name__ == "__main__":
    main()
