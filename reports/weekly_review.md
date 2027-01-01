# LootMath 自动化副业复盘看板

> 生成时间：`2027-01-01 19:46` · 线上站点：`https://leoliao0806xuan.github.io/autopilot-tool-hub/`

## 1. 站点资产与计算器深度
| 指标 | 数值 | 说明 |
| :--- | :---: | :--- |
| 总页面数 / 可索引数 | `68` / `66` | 空兑换码页（2 页）已自动 `noindex` |
| Steam 高单价工具 | `11` | 欧美成年玩家，主力变现层 |
| Roblox 流量工具 | `5` | 搜索引流层（COPPA 友好） |
| 有效兑换码页 | `3` / `5` | 全部强制带 `https://` 来源链接 |
| 待加深计算器（< 6 KB） | `4` | `anime-vanguards-traits` (4.6 KB), `fisch-value` (5.5 KB), `grow-a-garden` (5.3 KB), `sols-rng-odds` (4.0 KB) |

## 2. 无人化运行与 v7 质量闸门健康度
- **每日 09:17 云端自动任务**：已记录 `31` 次（路线图已完成 `20` 项 / 队列剩余 `4` 项；近 7 天 AI 实际产出 `5` 篇，跳过 `0` 次）
- **收录率与扩张节流**：`冷启动默认（待配 GSC API）` → 当前模式 `conservative_1_per_week`（周一至周五更新优先，周六最多 1 款达标新游，周日复核）
- **弱模型占比（近 7 天）**：`100.0%`（`5/5` 次落到 `flash-lite`；>50% 自动锁定为仅加深旧页）
- **闸门拦截统计（近 30 条）**：共拒绝 `2` 次 · Top 原因：Deepen validation failed (1), Official server doc unreachable (1)
- **主题密度提醒**：`palworld` (5 篇), `abiotic-factor` (4 篇)（重叠主题将自动合并进旧页）
- **Cloudflare `GH_PAT` 凭据寿命**：正常（已用 10 天 / 80 天提醒线）
- **最近一次自动产出**：`2027-01-02 cloud_daily/v6-radar+expand+patch+playwright (ok)`
- **最近一次 IndexNow 推送**：`2026-12-31 19:49:56 · live-incremental · HTTP 200 (5 URLs)`

## 3. 变现与招行收款就绪清单
| 模块 | 状态 | 下一步触发条件 |
| :--- | :---: | :--- |
| Cloudflare Web Analytics | ✅ 已生效 | 全站无 Cookie 隐私流量统计 |
| Google Analytics 4 (`lootTrack` 归因) | ✅ 已生效 (G-YB5M2GMTHC, Roblox 已隔离) | 仅在 Steam 页统计 `affiliate_click` / `copy_discord_summary` |
| Google Search Console & Bing | ✅ 已验证 | 观察收录页数与排名 8–20 位的长尾词 |
| Cloudflare Pages 实时热备镜像 | ✅ 已就绪 (https://lootmath-backup.pages.dev) | 默认带 `X-Robots-Tag: noindex` 防重，随时可一键切主站 |
| 独立 `.com` 域名 | ⏳ 待佣金解锁 | Shockbyte 首笔提现到 PayPal 后 0 垫资购买绑定 |
| Google AdSense（电汇招行 `CMBCCNBS`） | ⏳ 待绑定 .com 后申请 | 绑定 `.com` 后申请，Steam 页自动开启 3 广告位 |
| 游戏服务器高佣联盟（Shockbyte） | ✅ 已接入 (aff=11834) | 首月 70% 佣金（35 天成熟期，满 \$25 提现 PayPal） |
| 90 天止损观察线（Day `13` / `90`） | 🟢 深度集群增长中 | 主攻 Palworld / Abiotic / V Rising 三大集群；第 90 天日均点击 <20 则转零耗能维护 |

- **本地账本**：累计净进账 `¥0.00` · 已提现招行 `¥0.00` · 待提现 `¥0.00`

## 4. Steam 蓝海自动选题雷达（Top 5）
上次扫描：`2027-01-01 19:45:55`（共扫描 64 款 Steam 游戏，自动剔除红海与已覆盖游戏）：

| 评分 | 游戏名 | 价格 | 命中信号 | Steam 链接 |
| :---: | :--- | :---: | :--- | :--- |
| `149` | 7 Days to Die | \$44.99 | shockbyte_supported, dedicated_server, ccu:29647 | [Store](https://store.steampowered.com/app/251570/) |
| `149` | ICARUS | \$34.99 | shockbyte_supported, dedicated_server, ccu:28144 | [Store](https://store.steampowered.com/app/1149460/) |
| `134` | ASTRONEER | \$29.99 | shockbyte_supported, dedicated_server, ccu:13061 | [Store](https://store.steampowered.com/app/361420/) |
| `134` | Conan Exiles | \$39.99 | shockbyte_supported, dedicated_server, ccu:8473 | [Store](https://store.steampowered.com/app/440900/) |
| `122` | Necesse | \$14.99 | shockbyte_supported, dedicated_server, ccu:1188 | [Store](https://store.steampowered.com/app/1169040/) |

## 5. 老板每周 5 分钟复盘动作
1. 打开 **Cloudflare Web Analytics & Bing Webmaster**，先看 Bing 收录页数与展示量（对新站更快且影响 ChatGPT Search）。
2. 打开 **Google Search Console → Performance**，找曝光上升但排名在 8–20 位的关键词。
3. 检查上方弱模型占比与闸门拦截原因；若某 Steam 游戏起量，只需把它调到 `automation/roadmap.json` 第一位。
