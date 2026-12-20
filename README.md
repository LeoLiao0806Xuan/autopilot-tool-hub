# 极简工具港 ClearTool Hub（100% 合规全自动独立 SEO 微工具站群）

纯代码、零服务器成本、零平台封号风险的长期复利资产站。已接入 Antigravity 每日定时自动化 **`Autopilot Tool Hub Daily`**（每天 `09:00 Asia/Shanghai` 自动执行一次，严控为单日 1 项原子产出，远低于单次 5 小时 **20%** 额度上限）。

---

## 你唯一需要做的一次性接线（之后彻底不用管）

1. **开启后台每日自动化**：在 Antigravity 里打开 Automations 面板，把 **`Autopilot Tool Hub Daily`** 开关打开。
2. **绑定一个免费 GitHub 仓库（让网站自动上线公网）**：
   - 在 GitHub 新建公开空仓库 `autopilot-tool-hub` → Settings → Pages → Source 选 `GitHub Actions`。
   - 在本目录执行一次：
     ```powershell
     git remote add origin https://github.com/LeoLiao0806Xuan/autopilot-tool-hub.git
     git push -u origin main
     ```
   - 此后每日自动化每次产出新工具/新指南，都会自动 `build → verify → commit → push → GitHub Pages 自动上线 → IndexNow 推送必应/Yandex收录`。
3. **填入你的收款 / 广告位（可选，随时生效）**：编辑 [config/monetization.json](config/monetization.json)
   - `checkout_url_pro`：填入你的爱发电/面包多自动发卡链接（绑定你的微信/支付宝/招商银行）。
   - `adsense_client`：站点有自然流量后填入 Google AdSense `ca-pub-xxxx`，构建脚本会自动在全站插入合规广告位。

> **现实说明**：这是 100% 合规允许无人值守全自动运行的技术路径，但搜索引擎自然收录与起量需要数周到数月积累，不会保证 10 天内日入百元；你随时只需看下方进账命令即可。

---

## 常用命令（只看进账 & 手动触发）

```powershell
# 查看当前进账金额、待提现余额与站点总资产
python scripts/revenue.py status

# 登记进账 / 提现
python scripts/revenue.py add --source afdian --amount 29.9 --note 旗舰卡密自动成交
python scripts/revenue.py withdraw --amount 200 --note 提现至招商银行

# 手动跑一次完整构建校验发布
python scripts/deploy.py
```
