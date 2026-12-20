"""LootMath shared helpers: paths, JSON IO, secrets (env first, then gitignored local file), notifications."""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import urllib.request

HUB_DIR = Path(__file__).resolve().parent.parent
CFG_DIR = HUB_DIR / "config"
DATA_DIR = HUB_DIR / "data"
METRICS_DIR = DATA_DIR / "metrics"
AUTO_DIR = HUB_DIR / "automation"
REPORTS_DIR = HUB_DIR / "reports"
SECRETS_PATH = CFG_DIR / "secrets.local.json"  # gitignored; GitHub Actions uses repo secrets (env vars)

CN_TZ = timezone(timedelta(hours=8))


def now_cn() -> datetime:
    return datetime.now(CN_TZ)


def today_cn() -> str:
    return now_cn().strftime("%Y-%m-%d")


def load_json(p: Path, default=None):
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def secret(name: str) -> str:
    """Env var LOOTMATH_<NAME> wins (CI); falls back to config/secrets.local.json key <name> (lowercase)."""
    v = os.environ.get(f"LOOTMATH_{name.upper()}", "").strip()
    if v:
        return v
    local = load_json(SECRETS_PATH, {}) or {}
    return str(local.get(name.lower(), "") or "").strip()


def site_base() -> str:
    site = load_json(CFG_DIR / "site.json", {})
    dom = (site.get("custom_domain") or "").strip()
    return f"https://{dom}" if dom else site["base_url"].rstrip("/")


def http_json(url: str, payload: dict | None = None, headers: dict | None = None, timeout: int = 20, form: bytes | None = None):
    data = form if form is not None else (json.dumps(payload).encode("utf-8") if payload is not None else None)
    h = {"User-Agent": "LootMath-Autopilot/1.0"}
    if payload is not None and form is None:
        h["Content-Type"] = "application/json"
    if form is not None:
        h["Content-Type"] = "application/x-www-form-urlencoded"
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", errors="replace")
        return json.loads(body) if body.strip() else {}


def notify(text: str) -> list[str]:
    """Push an alert to the owner's private channels (Discord webhook / Telegram). Silent no-op if unset."""
    sent = []
    hook = secret("discord_webhook_url")
    if hook:
        try:
            http_json(hook, {"content": text[:1900]})
            sent.append("discord")
        except Exception as e:  # noqa: BLE001
            print(f"[WARN] Discord notify failed: {e}")
    tg_tok, tg_chat = secret("telegram_bot_token"), secret("telegram_chat_id")
    if tg_tok and tg_chat:
        try:
            http_json(f"https://api.telegram.org/bot{tg_tok}/sendMessage", {"chat_id": tg_chat, "text": text[:3900], "disable_web_page_preview": True})
            sent.append("telegram")
        except Exception as e:  # noqa: BLE001
            print(f"[WARN] Telegram notify failed: {e}")
    return sent
