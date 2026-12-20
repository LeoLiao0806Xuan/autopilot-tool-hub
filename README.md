# VRAMCalc — Automated Global AI Hardware & LLM Cost Matrix

High-authority English programmatic reference site built for **Google AdSense** (direct USD wire to China Merchants Bank `CMBCCNBS`) + optional **Cloud GPU / API affiliate links**.

- **Live URL**: `https://leoliao0806xuan.github.io/autopilot-tool-hub/`
- **Current Scale**: 14 GPUs/Apple Silicon × 16 Models + API Cost Break-Even Calculator + 80 `Can-It-Run` pages + 6 technical guides = **118 indexed pages**
- **Automation**: **`Autopilot Tool Hub Daily`** runs every day at `09:00 Asia/Shanghai` (strictly 1 queued GPU/model/guide per run, guarded by `budget_guard.py` to stay well under 20% of a 5-hour quota window).

## One-Time Monetization Setup (When Ready)
1. **Custom Domain for AdSense**: Once Google Search Console shows steady impressions, buy a cheap `.com` domain (~¥70/yr) and add it in GitHub Pages Settings (`Custom domain`).
2. **AdSense + CMB Wire**: Edit `config/monetization.json` with your `adsense_client` (`ca-pub-xxxx`) and optional `cloud_gpu_affiliate_url` / `api_affiliate_url`. AdSense wires USD monthly to China Merchants Bank (`SWIFT: CMBCCNBS`, W-8BEN 0% US tax withholding).
3. **Check Revenue Anytime**:
   ```powershell
   python scripts/revenue.py status
   ```
