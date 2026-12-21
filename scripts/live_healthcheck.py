"""LootMath — Post-Deploy Live Production Healthcheck.

Probes live GitHub Pages URLs after deployment to verify HTTP 200 status,
expected core content, Shockbyte affiliate presence on Steam pages, and valid
sitemap.xml / robots.txt. Exits non-zero on failure so GitHub Actions opens
an automated alert issue (emailing the repo owner).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import time
import urllib.request

HUB_DIR = Path(__file__).resolve().parent.parent
SITE_CFG = HUB_DIR / "config" / "site.json"


def fetch(url: str, retries: int = 2, timeout: int = 15) -> tuple[int, str]:
    last_err = ""
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "LootMath-LiveHealthcheck/1.0"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                code = resp.getcode()
                body = resp.read().decode("utf-8", errors="ignore")
                return code, body
        except Exception as e:
            last_err = str(e)
            if attempt < retries:
                time.sleep(3)
    return 0, last_err


def main() -> None:
    cfg = json.loads(SITE_CFG.read_text(encoding="utf-8"))
    base = (cfg.get("base_url") or "").rstrip("/")
    assert base.startswith("https://"), f"Invalid base_url in config/site.json: {base}"

    checks = [
        ("/", ("LootMath", "Steam", "G-YB5M2GMTHC")),
        ("/calc/server-ram-calc/", ("Steam Co-op Dedicated Server RAM", "aff=11834", "G-YB5M2GMTHC")),
        ("/calc/palworld-breeding/", ("Palworld", "aff=11834")),
        ("/calc/valheim-crafting/", ("Valheim", "aff=11834")),
        ("/sitemap.xml", ("<urlset", "/calc/server-ram-calc/")),
        ("/robots.txt", ("Sitemap:",)),
    ]

    failures: list[str] = []
    for path, must_have in checks:
        url = base + path
        code, body = fetch(url)
        if code != 200:
            failures.append(f"{url} -> HTTP {code} ({body[:120]})")
            continue
        missing = [needle for needle in must_have if needle not in body]
        if missing:
            failures.append(f"{url} -> HTTP 200 but missing {missing}")
        else:
            print(f"[PASS] Live probe OK: {url} (HTTP 200)")

    if failures:
        print("[FAIL] Live healthcheck detected issues:")
        for f in failures:
            print(f"  - {f}")
        sys.exit(1)

    print(f"[OK] All {len(checks)} live production probes passed.")


if __name__ == "__main__":
    main()
