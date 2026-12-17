# Capacity Plan: 单兵技术作者与站点运营精力预算 (≤ 1.5h / Week)

**Period:** 2026-Q4 / 2027-Q1 (13 Weeks) | **Team Size:** 1 Maintainer (`rbbtsn0w`) + AI Agent Automation  
**Hard Operational Cap:** **≤ 1.5 小时 / 周（90 分钟）** 用于站点运营、双端发布运维与数据分析

---

## 1. Current Utilization & Context

维护者同时承担多条高密度工程线：**3 款上架 macOS 原生工具（Levelory / ParcelScope / Fubiao）迭代**、**核心开源基建（`wechat-publisher`）维护**，以及**深度技术博客创作与双端分发**。若站点运维与发布摩擦失控，会直接挤占产品研发与深度写作时间（导致本地积压 3 篇待发新文）。

### 流程优化前后耗时对比 (`process-optimization`)

| 环节 | 改造前（手工分散流程） | 改造后（`ops-preflight.py` + SOP） | 单次节省 |
| --- | --- | --- | --- |
| **发布前核验与远端冲突预防** | 手工查 `git status`、忘跑 `git pull` 被拒、单篇手敲 `prepublish_check.py`、手工检查封面与 `JEKYLL_ENV` | 一键 `python3 tools/ops-preflight.py --build` 全链路校验 | **~15–20 分钟/次** |
| **微信草稿适配前检** | 手工翻找对应草稿、漏跑 `--dry-run` 导致占位符报错返工 | `ops-preflight.py` 自动匹配输出精确 `wechat-pub --dry-run` 命令 | **~5–10 分钟/次** |
| **GA4 运营数据分析** | 人工打开控制台被 77% 爬虫噪声误导，反复下钻排查 | 固化 `monthly-seo-and-ga-review.md` 去噪 MCP 模板（可配 `/schedule`） | **~25 分钟/周** |
| **故障排查与回溯** | 翻 GitHub Actions 日志猜原因 | `deploy-and-translation-recovery.md` 精确诊断命令直接定位 | **~20–30 分钟/次** |

---

## 2. Weekly Operational Time Budget (Hard Cap: 90 min / week)

以每周发布 **1 篇**技术文章（双端同步）+ 每周 **1 次**常规巡检为基准负载：

| 运营工作项 | 频率 | 预算耗时 (分钟/周) | 执行方式与自动化边界 |
| --- | --- | ---: | --- |
| **双端发布执行**（完稿 → `ops-preflight` → `git push` → `wechat-pub`） | 每周 ~1 篇 | **15 分钟** | 脚本化预检 + 人手确认提交与公众号草稿终审（目标 ≤ 15 分钟/篇） |
| **周度去噪 GA4 & CI 巡检**（`status-report`） | 每周一 1 次 | **15 分钟** | MCP 自动拉数生成简报，维护者仅花 5–10 分钟审阅异常项与决策 |
| **月度 SEO 内链 & 依赖/LFS 维护**（折算周均） | 每月 1 次（~60 分钟） | **15 分钟** | `ops-preflight.py --all` + 核查 Dependabot/LFS/外链，均摊 15 分钟/周 |
| **缓冲余量（Buffer for Incidents & Reviews）** | 按需 | **45 分钟** | 留给突发构建失败修复、回复周报/评论或审批类似 `CR-001` 的变更 |
| **合计（Total Allocated + Buffer）** | — | **90 分钟 (1.5h)** | **常规纯执行耗时仅 45 分钟/周（利用率 50%），预留 50% 缓冲应对突发故障** |

---

## 3. Capacity Summary

- **每周站点运维总预算上限**：`1.5 小时/周`（90 分钟）
- **常规计划内消耗（BAU）**：`0.75 小时/周`（45 分钟，占预算 50%）
- **突发与演进缓冲（Contingency Buffer）**：`0.75 小时/周`（45 分钟，符合运维支持类工作 50–60% 目标利用率原则，防止突发排障挤占主业）
- **触发降级阈值（Over-allocation Guardrail）**：一旦单周站点运维耗时突破 `90 分钟`，必须暂停非关键外观/主题微调，优先把重复手工作业下沉为脚本或 Runbook。

---

## 4. Bottlenecks & Automation Boundaries

| 瓶颈环节 | 保持人工（Human-in-the-loop） | 交由脚本 / Agent 自动化 |
| --- | --- | --- |
| **技术事实核验与观点定稿** | 人工最终把关技术严谨性与代码示例真实性 | Agent 协助静态代码检查与结构审计 |
| **Git `commit / push / merge` 与高风险变更** | 严格由人工授权触发（遵守 `AGENTS.md` Law 4/5） | `ops-preflight.py` 自动完成拉取预警、封面与结构校验 |
| **GA4 指标拉取与简报汇总** | 人工阅读结论并决定下周选题/推广重心 | `google-analytics` MCP + `/schedule` 自动按去噪模板生成周报 |
| **微信公众号最终群发** | 人工在公众号后台预览后点击群发 | `wechat-pub --dry-run` 与草稿写入自动化 |

---

## 5. Scenario Trade-offs

| 情景假设 | 对精力预算与产出的影响 | 建议决策 |
| --- | --- | --- |
| **维持现状（不修复 `CR-001` 静默故障）** | 每次发新文都要人工补查翻译和 Google 索引，隐性返工易突破 90 分钟预算 | ❌ 不推荐；优先合入 `CR-001` 消除静默失效 |
| **接入 Cloudflare Free 边缘清洗 + `/schedule` 周报** | 减少人工甄别 GA4 爬虫噪声的耗时，使周度巡检稳定在 10 分钟内 | ✅ **推荐**；用零资金成本换取确定性时间节省 |
| **周产 2 篇以上且全部手工适配双端** | 双端适配耗时升至 30–40 分钟/周，缓冲压缩至 20% 以下 | ⚠️ 若进入高产周，可仅对重点长文同步微信，其余仅发博客或卡片 |
