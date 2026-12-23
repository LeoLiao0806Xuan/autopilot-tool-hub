# LootMath 自动化副业复盘看板

> 生成时间：`2026-12-23 18:59` · 线上站点：`https://leoliao0806xuan.github.io/autopilot-tool-hub/`

## 1. 站点资产与计算器深度
| 指标 | 数值 | 说明 |
| :--- | :---: | :--- |
| 总页面数 / 可索引数 | `55` / `53` | 空兑换码页（2 页）已自动 `noindex` |
| Steam 高单价工具 | `8` | 欧美成年玩家，主力变现层 |
| Roblox 流量工具 | `5` | 搜索引流层（COPPA 友好） |
| 有效兑换码页 | `3` / `5` | 全部强制带 `https://` 来源链接 |
| 待加深计算器（< 6 KB） | `4` | `anime-vanguards-traits` (4.6 KB), `fisch-value` (5.5 KB), `grow-a-garden` (5.3 KB), `sols-rng-odds` (4.0 KB) |

## 2. 无人化运行与推送健康度
- **每日 09:17 云端自动任务**：已记录 `9` 次（路线图已完成 `12` 项 / 队列剩余 `4` 项；近 7 天 AI 实际产出 `3` 篇，跳过 `0` 次）
- **最近一次自动产出**：`2026-12-24 cloud_daily/radar+playwright+deploy (ok)`
- **最近一次 IndexNow 推送**：`2026-12-23 07:20:33 · live-incremental · skipped (0 changed) (0 URLs)`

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
| 90 天止损观察线（Day `4` / `90`） | 🟢 深度集群增长中 | 主攻 Palworld / Abiotic / V Rising 三大集群；第 90 天日均点击 <20 则转零耗能维护 |

- **本地账本**：累计净进账 `¥0.00` · 已提现招行 `¥0.00` · 待提现 `¥0.00`

## 4. Steam 蓝海自动选题雷达（Top 5）
上次扫描：`2026-12-23 18:58:37`（共扫描 55 款 Steam 游戏，自动剔除红海与已覆盖游戏）：

| 评分 | 游戏名 | 价格 | 命中信号 | Steam 链接 |
| :---: | :--- | :---: | :--- | :--- |
| `68` | Modulus: Factory Automation | \$17.49 | search:automation factory, fit:factory, fit:automat | [Store](https://store.steampowered.com/app/2779120/) |
| `54` | Color Factory: Automation Meets Canvas | \$2.99 | search:automation factory, fit:factory, fit:automat | [Store](https://store.steampowered.com/app/3454660/) |
| `54` | Text Factory: Automation | \$2.09 | search:automation factory, fit:factory, fit:automat | [Store](https://store.steampowered.com/app/4827670/) |
| `50` | DUNGEON ARTIFACT | \$7.99 | new_releases, fit:dungeon, indie_paid_band | [Store](https://store.steampowered.com/app/2144220/) |
| `50` | Relocate Motorhomes Simulator | \$19.99 | new_releases, fit:sim, indie_paid_band | [Store](https://store.steampowered.com/app/5174850/) |

## 5. 老板每周 5 分钟复盘动作
1. 打开 **Cloudflare Web Analytics**，看哪几个计算器页访问最多、跳出率最低。
2. 打开 **Google Search Console → Performance**，找曝光上升但排名在 8–20 位的关键词。
3. 如发现某个 Steam 游戏起量，只需把该游戏调整到 `automation/roadmap.json` 第一位，明早 09:00 自动加深。
