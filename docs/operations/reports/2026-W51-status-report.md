# Status Report: RbBtSn0w 个人技术站与双端分发 — 2026-W51

**Author:** Antigravity (Operations OKR) | **Date:** 2026-12-17  
**Data Window:** Last 30 Days (`2026-11-17` – `2026-12-17`) vs. Previous 30 Days (`2026-10-18` – `2026-11-16`)  
**GA4 Property:** `rbbtsn0w` (`properties/520868686`, Measurement ID `G-KFQDD1ZKT6`, TZ `Asia/Shanghai`)

---

## Executive Summary

过去 30 天站点的**真实阅读质量大幅提升**：剔除新加坡与中国 Windows 桌面端的 0 参与度 `(direct)` 机器流量后，全站有效互动会话（`engagedSessions`）同比增长 **+33.9%**（62 → 83），真实总互动时长暴增 **+175.1%**（4,963 秒 → 13,653 秒），整体参与度从 `17.8%` 跃升至 `30.5%`。周报分发（Fatbobman Weekly 第 165 期与 Substack）贡献了最强的深度阅读流量。但与此同时，**基础设施存在 3 处“绿灯假象”静默故障**：Google Indexing API 每次提交均因未启用 API 返回 `403`、GAS 翻译代理对近期 8 篇文章全部转换失败且未回推英文译文、月度外链巡检 `htmlproofer` 在 CI 中加载失败并被 `|| echo` 吞掉，亟需修复。

---

## Overall Status: 🟡 At Risk

- **内容与阅读质量（O1）**：🟢 真实读者参与度与停留时长大幅改善，近期技术专题切中受众。
- **自然搜索增量（O1）**：🟡 搜索落地读者停留极高（`google / organic` 平均 421.6 秒），但 30 天仅 13 次会话，且受 Indexing API 403 与未建 Search Console 观测限制。
- **基础设施可靠性（O3）**：🔴 `pages-deploy.yml` 与 `maintenance.yml` 虽然状态显示 `success`，但存在翻译失败、Indexing API 403 与 `htmlproofer` 未执行三项静默失效。

---

## Key Metrics

### 1. 原始全量口径 vs. 去噪真实读者口径

> **去噪规则（GA4 Data API 已验证）**：排除 `sessionSourceMedium == "(direct) / (none)"` 且 `operatingSystem == "Windows"` 且 `country IN ["Singapore", "China"]` 的会话。过去 30 天该噪点切片共产生 `937` 次会话、`0` 次有效互动、`935` 次浏览、总停留仅 `3` 秒（占全站原始会话的 `77.4%`）。

| 指标 | 原始全量 (近30天) | 原始全量 (前30天) | 去噪真实口径 (近30天) | 去噪真实口径 (前30天) | 去噪环比 | 状态 |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| 会话数 (`sessions`) | 1,210 | 1,032 | **272** | 348 | -21.8% | 🟡 |
| 有效互动会话 (`engagedSessions`) | 83 | 62 | **83** | 62 | **+33.9%** | 🟢 |
| 活跃用户 (`activeUsers`) | 1,145 | 990 | **210** | 310 | -32.3% | 🟡 |
| 新用户 (`newUsers`) | 1,139 | 984 | **204** | 304 | -32.9% | 🟡 |
| 页面浏览量 (`screenPageViews`) | 1,295 | 1,088 | **360** | 408 | -11.8% | 🟡 |
| 总互动时长 (`userEngagementDuration`) | 13,656 秒 | 4,978 秒 | **13,653 秒** | 4,963 秒 | **+175.1%** | 🟢 |
| 平均会话时长 | 31.8 秒 | 23.2 秒 | **141.3 秒** | 68.4 秒 | **+106.6%** | 🟢 |
| 参与度 (`engagementRate`) | 6.86% | 6.01% | **30.51%** | 17.82% | **+12.7 pp** | 🟢 |
| 跳出率 (`bounceRate`) | 93.14% | 93.99% | **69.49%** | 82.18% | **-12.7 pp** | 🟢 |

### 2. 纯外部可归因渠道汇总（排除全部 `(direct) / (none)`）

| 渠道 (`sessionSourceMedium`) | 会话数 | 有效互动会话 | 活跃用户 | 浏览量 | 平均会话时长 | 参与度 | 状态 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **外部归因渠道合计**（近30天 vs 前30天 160/44） | **183** | **65** | **130** | **242** | **189.5 秒** | **35.52%** | 🟢 |
| `fatbobman weekly issue 165 / web` | 82 | 33 | 58 | 126 | 241.1 秒 | 40.24% | 🟢 |
| `substack / email` | 52 | 18 | 38 | 52 | 140.8 秒 | 34.62% | 🟢 |
| `google / organic` | 13 | 6 | 8 | 17 | 421.6 秒 | 46.15% | 🟡 |
| `github.com / referral` | 6 | 5 | 2 | 14 | 96.9 秒 | 83.33% | 🟢 |
| `cn.bing.com / referral` | 4 | 2 | 3 | 3 | 211.3 秒 | 50.00% | 🟡 |

### 3. Top 有效阅读文章与自然搜索落地页（近 30 天）

| 页面路径 (`pagePath`) | 有效互动会话 | 会话数 | 浏览量 | 平均会话时长 | 备注 |
| --- | ---: | ---: | ---: | ---: | --- |
| `/posts/ios-app-resizability-retire-uiscreen-main/` | **54** | 134 | 139 | 148.1 秒 | 全站第一流量入口；另有英文译版浏览 4 次（累计 472s 互动） |
| `/`（首页） | **26** | 76 | 101 | 16.8 秒 | 首页导航入口 |
| `/posts/swiftui-cofounders-hybrid-stack-ai-apps/` | **9** | 17 | 15 | 190.3 秒 | 跳出率最低（47.1%）的深度文章 |
| `/posts/cost-aware-apple-ci-design/` | **4** | 10 | 9 | 229.6 秒 | 深度技术长尾表现稳定 |
| `/posts/macos-app-sandbox-read-only-bookmark-atomic-replace/` | **3** | 4 | 5 | 30.3 秒 | 新发 Sandbox 专题 |
| `/posts/safari-extension-macos-deterministic-state-sync-replay/` | **3** | 8 | 8 | 4.5 秒 | 受直接扫描稀释均值 |
| `/posts/alist-webdav-nas-sync/` | **2** | 21 | 18 | 31.8 秒 | 兼有 `google / organic` 2 次搜索落地（平均 78.4s） |
| `/posts/sdd-series-part-1-evolution/` ~ `part-4` | **8（合计）** | 30 | 30 | 38.7–105.5 秒 | `part-1` 获 `google / organic` 2 次搜索落地（平均 1,286.7s） |

- **实时观测**：基线采集时刻最近 30 分钟有 `1` 位活跃用户正在阅读《AVFoundation 音频闪避：音量渐变、语音停顿与 Swift 并发边界》。
- **历史 404 线索**：GA4 记录到 `/blog/2018/09/20/RACObserve` 触发 1 次 `404: Page not found`。

---

## Accomplishments This Period

1. **真实读者粘性显著增强**：去噪后总互动时长由 1.38 小时提升至 **3.79 小时**（+175%），`substack / email` 有效互动由前 30 天的 8 次提升至 18 次（+125%）。
2. **完成入口文章内链首轮补强**：为 `/posts/ios-app-resizability-retire-uiscreen-main/` 和 `/posts/swiftui-cofounders-hybrid-stack-ai-apps/` 补全了面向新发布及已发布深度文的内链承接。
3. **完成 CI/CD 与资产基建实测审计**：通过 `gh run view` 精确定位三处一直报绿但实质失效的自动化环节；确认 Git LFS（172 个追踪对象）工作正常。

---

## In Progress

| Item | Owner | Status | ETA | Notes |
| --- | --- | --- | --- | --- |
| 3 篇 12 月新文章及 2 篇内链改动待发布 | Maintainer / Agent | 本地待提交 | 2026-W51 | 工作区含 `2026-12-14`/`2026-12-15` 3 篇新文 |
| 全站内链拓扑审计与孤岛修补 | Operations (Phase 2) | 进行中 | 2026-12-17 | 覆盖全部 `_posts/` |
| 双端发布一键前检脚本与 Runbook 固化 | Operations (Phase 3) | 待执行 | 2026-12-17 | `tools/ops-preflight.py` + 3 份 Runbook |
| 外部边缘层评估与 CI 加固 CR 草案 | Operations (Phase 4) | 待执行 | 2026-12-17 | `vendor-review` + `CR-001` |

---

## Risks and Issues

*(详情与矩阵评级见 [risk-register.md](../risk-register.md))*

| Risk / Issue | Impact | Mitigation | Owner |
| --- | --- | --- | --- |
| **Google Indexing API 100% 返回 403**（项目 `79927614744` 未启用该 API） | High（新文每次上线均未通知 Google，且 CI 绿灯掩盖问题） | 在 GCP 启用 Indexing API 或评估 Search Console Sitemap，并通过 `CR-001` 增加 Step Summary 与 `::warning::` 告警 | Maintainer |
| **GAS 翻译代理近期 8 篇文章全部 `changed inline markers` 失败** | High（`2026-11-14` 至 `2026-12-06` 新文无英文译文回推） | 排查 `tools/translate-posts.rb` 内联占位符校验逻辑，增加失败汇总提示（见 `CR-001`） | Maintainer |
| **`maintenance.yml` 月度 `htmlproofer` 加载失败且吞错** | Medium（外链腐烂无法在月度巡检中被发现） | 在 `CR-001` 中检查 `maintenance.yml` 执行环境与 `Gemfile` `:test` 组安装，去掉静默吞错 | Maintainer |
| **GA4 `(direct)` 机器流量占 77.4%** | Medium（严重扭曲跳出率与平均停留时间，干扰内容判断） | 使用本文去噪过滤条件；评估接入 Cloudflare Free Bot 过滤 | Maintainer |

---

## Decisions Needed

| Decision | Context | Deadline | Recommended Action |
| --- | --- | --- | --- |
| 是否在 GCP 项目 `79927614744` 启用 Web Search Indexing API 或移除该步骤 | 近两次发布（`47595751099`、`46364832019`）均返回 403 且官方仅面向 JobPosting/BroadcastEvent | 2026-W52 | 先合入 `CR-001` 消除静默忽略，再决定启用 API 或改用 Search Console Sitemap 自动抓取 |
| 是否为 `rbbtsn0w.me` 接入 Cloudflare Free 代理层 | 可显著清洗 Singapore/China Windows 爬虫噪点并提供独立边缘分析 | 2026-W52 | 参考 Phase 4 `vendor-review-edge-and-indexing.md` 评估后拍板 |
| 是否批量提交工作区 3 篇新文 + 2 篇内链更新 | `ios-app-resizability` 新加的内链依赖 `2026-12-14`/`2026-12-15` 新文上线 | 本周发布窗口 | 验收门禁全部通过后一次性 `git commit && git push` |

---

## Next Period Priorities

1. **完成站点内链修补并发布积压 3 篇新文**：打通高流量文章向深度文的站内导流，消除 404 依赖。
2. **修复 CI 静默失败与可观测性盲区**：评审并决策 `CR-001`（Indexing API 告警、翻译失败汇总、`maintenance.yml` `htmlproofer` 修复）。
3. **建立每周一固定 15 分钟复盘习惯**：通过 `tools/ops-preflight.py` 与去噪 GA4 查询模板，将周度运维控制在 ≤ 1.5 小时预算内。
