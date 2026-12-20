"""LootMath — 全自动 CI/CD 部署脚本（构建 → 校验 → Git 提交推送 → IndexNow 推送）。"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import time

HUB_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = HUB_DIR / "scripts"


def run(cmd: list[str], allow_fail: bool = False) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=str(HUB_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.stdout.strip():
        print(proc.stdout.strip())
    if proc.returncode != 0 and proc.stderr.strip():
        print(proc.stderr.strip())
    if proc.returncode != 0 and not allow_fail:
        sys.exit(proc.returncode)
    return proc


def main() -> None:
    parser = argparse.ArgumentParser(description="全自动构建校验推送流水线")
    parser.add_argument("--fast", action="store_true", help="使用快速静态校验（仅在未改计算器/模板时跳过 Playwright）")
    parser.add_argument("--skip-browser", action="store_true", help="强制跳过 Playwright 浏览器校验")
    args = parser.parse_args()

    # 1. 构建静态站
    run([sys.executable, str(SCRIPTS_DIR / "build_site.py")])

    # 2. 校验链接、兑换码来源、noindex、XML（改动计算器/模板时自动升级为完整 Playwright）
    vcmd = [sys.executable, str(SCRIPTS_DIR / "verify_site.py")]
    use_fast = args.fast
    if args.skip_browser:
        use_fast = True
    elif args.fast and (HUB_DIR / ".git").exists():
        changed = run(["git", "status", "--porcelain"], allow_fail=True).stdout
        touches_calc = any(
            ("site_src/calculators/" in line or "scripts/build_site.py" in line)
            for line in changed.splitlines()
        )
        if touches_calc:
            print("[INFO] 检测到计算器或模板变更，自动启用完整 Playwright 校验")
            use_fast = False
    if use_fast:
        vcmd.append("--fast")
    run(vcmd)

    # 2.5 刷新老板复盘看板（reports/weekly_review.md）
    rev_script = SCRIPTS_DIR / "review_dashboard.py"
    if rev_script.exists():
        run([sys.executable, str(rev_script)], allow_fail=True)

    # 3. Git 初始化与自动提交
    if not (HUB_DIR / ".git").exists():
        run(["git", "init", "-b", "main"])
    run(["git", "add", "-A"])
    status = run(["git", "status", "--porcelain"], allow_fail=True)
    if status.stdout.strip():
        msg = f"auto: update LootMath ({datetime.now().strftime('%Y-%m-%d %H:%M')})"
        run(["git", "commit", "-m", msg])
        print(f"[OK] Git 已提交：{msg}")
    else:
        print("[SKIP] 无新文件变更需要提交")

    # 4. 检测是否已绑定远程 GitHub 仓库，绑定则自动推送（含 3 次退避自愈重试）+ 实时 IndexNow
    remotes = run(["git", "remote"], allow_fail=True).stdout.strip().splitlines()
    if "origin" in remotes:
        pushed = False
        for attempt, delay in enumerate((5, 15, 0), start=1):
            push_proc = run(["git", "push", "-u", "origin", "main"], allow_fail=True)
            if push_proc.returncode == 0:
                pushed = True
                break
            if delay:
                print(f"[RETRY] Git 推送第 {attempt} 次失败，{delay}s 后自动重试...")
                time.sleep(delay)
        if pushed:
            print("[OK] 已自动推送至 GitHub，GitHub Pages 将自动上线部署！")
            run([sys.executable, str(SCRIPTS_DIR / "promote_ping.py"), "--live"], allow_fail=True)
        else:
            print("[WARN] Git 推送连续 3 次未成功，本地构建与提交已安全保留。")
            run([sys.executable, str(SCRIPTS_DIR / "promote_ping.py")], allow_fail=True)
    else:
        print("[INFO] 尚未绑定远程仓库 origin（绑定一次 GitHub 空仓库后，后续每日将全自动发布上线）。")
        run([sys.executable, str(SCRIPTS_DIR / "promote_ping.py")], allow_fail=True)


if __name__ == "__main__":
    main()
