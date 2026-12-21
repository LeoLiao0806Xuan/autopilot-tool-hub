"""LootMath — IndexNow 增量/全量搜索引擎收录自动推送器。

支持 --changed-only：对比 data/indexnow_state.json 中的上次已推送 content_hash，
仅向 IndexNow 提交新增或内容发生实质变化的 URL（避免每天重复推送未改动的旧页，
且仅在 Pages 正式部署并探活通过后触发，彻底杜绝搜索引擎抓到 404）。
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import time
import urllib.parse
import urllib.request

HUB_DIR = Path(__file__).resolve().parent.parent
CFG_DIR = HUB_DIR / "config"
DATA_DIR = HUB_DIR / "data"
MANIFEST_PATH = DATA_DIR / "build_manifest.json"
LOG_PATH = DATA_DIR / "promote_log.json"
STATE_PATH = DATA_DIR / "indexnow_state.json"


def append_log(entry: dict) -> None:
    logs = []
    if LOG_PATH.exists():
        try:
            logs = json.loads(LOG_PATH.read_text(encoding="utf-8"))
        except Exception:
            logs = []
    logs.append(entry)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOG_PATH.write_text(json.dumps(logs[-50:], ensure_ascii=False, indent=2), encoding="utf-8")


def load_state() -> dict[str, str]:
    if STATE_PATH.exists():
        try:
            data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items()}
        except Exception:
            pass
    return {}


def main() -> None:
    parser = argparse.ArgumentParser(description="IndexNow & 百度收录推送")
    parser.add_argument("--live", action="store_true", help="真实发起网络推送（否则仅演练预览）")
    parser.add_argument("--changed-only", action="store_true", help="仅推送新增或 content_hash 变化的 URL")
    args = parser.parse_args()

    site = json.loads((CFG_DIR / "site.json").read_text(encoding="utf-8"))
    deploy = json.loads((CFG_DIR / "deploy.json").read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    indexable_entries = [u for u in manifest.get("urls", []) if u.get("indexable", True)]
    prev_hashes = load_state()
    if args.changed_only and prev_hashes:
        urls = [
            u["url"]
            for u in indexable_entries
            if prev_hashes.get(u["url"]) != str(u.get("content_hash") or "")
        ]
    else:
        urls = [u["url"] for u in indexable_entries]

    base = (manifest.get("base_url") or site["base_url"]).rstrip("/")
    host = urllib.parse.urlparse(base).netloc
    key = site["indexnow_key"]
    key_location = f"{base}/{key}.txt"

    result = {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "mode": ("live-incremental" if args.changed_only else "live") if args.live else "dry-run",
        "url_count": len(urls),
        "indexnow": "skipped (0 changed)" if not urls else "skipped",
        "baidu": "skipped",
    }

    if not urls:
        print("[OK] IndexNow 增量检查：无新增或内容变更的 URL，跳过重复推送。")
        append_log(result)
        return

    if not args.live:
        print(f"[DRY-RUN] 准备向 IndexNow ({host}) 推送 {len(urls)} 个 URL（验证文件：{key_location}）")
        append_log(result)
        return

    ping_ok = False
    if deploy.get("enable_indexnow", True):
        payload = json.dumps({
            "host": host,
            "key": key,
            "keyLocation": key_location,
            "urlList": urls,
        }).encode("utf-8")
        for attempt in (1, 2):
            try:
                req = urllib.request.Request(
                    "https://api.indexnow.org/indexnow",
                    data=payload,
                    headers={"Content-Type": "application/json; charset=utf-8"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    result["indexnow"] = f"HTTP {resp.status}"
                    print(f"[OK] IndexNow 推送响应：HTTP {resp.status} ({len(urls)} URLs)")
                    ping_ok = 200 <= resp.status < 300
                    break
            except Exception as e:
                result["indexnow"] = f"error: {e}"
                if attempt == 1:
                    print(f"[RETRY] IndexNow 首次推送超时/失败，5s 后重试：{e}")
                    time.sleep(5)
                else:
                    print(f"[WARN] IndexNow 推送跳过/失败：{e}")

    if ping_ok:
        new_hashes = {u["url"]: str(u.get("content_hash") or "") for u in indexable_entries}
        STATE_PATH.write_text(json.dumps(new_hashes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    append_log(result)


if __name__ == "__main__":
    main()
