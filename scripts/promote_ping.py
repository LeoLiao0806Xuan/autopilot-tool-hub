"""LootMath — IndexNow / 搜索引擎收录自动推送器。"""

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


def main() -> None:
    parser = argparse.ArgumentParser(description="IndexNow & 百度收录推送")
    parser.add_argument("--live", action="store_true", help="真实发起网络推送（否则仅演练预览）")
    args = parser.parse_args()

    site = json.loads((CFG_DIR / "site.json").read_text(encoding="utf-8"))
    deploy = json.loads((CFG_DIR / "deploy.json").read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    urls = [u["url"] for u in manifest.get("urls", []) if u.get("indexable", True)]
    base = (manifest.get("base_url") or site["base_url"]).rstrip("/")
    host = urllib.parse.urlparse(base).netloc
    key = site["indexnow_key"]
    key_location = f"{base}/{key}.txt"

    result = {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "mode": "live" if args.live else "dry-run",
        "url_count": len(urls),
        "indexnow": "skipped",
        "baidu": "skipped",
    }

    if not args.live:
        print(f"[DRY-RUN] 准备向 IndexNow ({host}) 推送 {len(urls)} 个 URL（验证文件：{key_location}）")
        append_log(result)
        return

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
                    print(f"[OK] IndexNow 推送响应：HTTP {resp.status}")
                    break
            except Exception as e:
                result["indexnow"] = f"error: {e}"
                if attempt == 1:
                    print(f"[RETRY] IndexNow 首次推送超时/失败，5s 后重试：{e}")
                    time.sleep(5)
                else:
                    print(f"[WARN] IndexNow 推送跳过/失败（站点上线后会自动生效）：{e}")

    b_site = (deploy.get("baidu_site") or "").strip()
    b_token = (deploy.get("baidu_token") or "").strip()
    if b_site and b_token:
        api = f"http://data.zz.baidu.com/urls?site={urllib.parse.quote(b_site)}&token={urllib.parse.quote(b_token)}"
        try:
            req = urllib.request.Request(
                api,
                data="\n".join(urls).encode("utf-8"),
                headers={"Content-Type": "text/plain"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                body = resp.read().decode("utf-8", errors="ignore")
                result["baidu"] = f"HTTP {resp.status}: {body[:120]}"
                print(f"[OK] 百度推送响应：{result['baidu']}")
        except Exception as e:
            result["baidu"] = f"error: {e}"
            print(f"[WARN] 百度推送失败：{e}")

    append_log(result)


if __name__ == "__main__":
    main()
