# Runbook: 周度 / 月度去噪 GA4 与 SEO 复盘 SOP

**Owner:** Maintainer / Operations Agent | **Frequency:** Weekly (每周一 15 分钟) & Monthly (每月 20 日后 30 分钟)  
**Last Updated:** 2026-12-17 | **Last Run:** 2026-12-17

---

## Purpose

固化基于 `google-analytics` MCP（Property `520868686`）的去噪数据分析与全站 SEO 内链巡检标准，彻底屏蔽 Singapore/China Windows 0 参与度机器流量对内容决策的干扰，并将周度简报控制在 **15 分钟以内**。

---

## Prerequisites

- [ ] `google-analytics` MCP 已连接且授权可读 Property `520868686`（`rbbtsn0w`）。
- [ ] 本地终端可执行 `python3` 与 `/opt/homebrew/bin/gh`。

---

## Procedure

### Step 1: 执行去噪核心流量对照（Weekly — 5 分钟）

调用 `google-analytics` MCP `run_report`，固定传入以下**去噪 `dimension_filter`**（排除来自新加坡和中国 Windows 桌面端的 `(direct) / (none)` 机器扫描流量）：

```json
{
  "property_id": "520868686",
  "date_ranges": [
    { "name": "Last30Days", "start_date": "30daysAgo", "end_date": "today" },
    { "name": "Prev30Days", "start_date": "60daysAgo", "end_date": "31daysAgo" }
  ],
  "dimensions": [],
  "metrics": [
    "sessions",
    "engagedSessions",
    "activeUsers",
    "screenPageViews",
    "userEngagementDuration",
    "averageSessionDuration",
    "engagementRate",
    "bounceRate"
  ],
  "dimension_filter": {
    "not_expression": {
      "and_group": {
        "expressions": [
          {
            "filter": {
              "field_name": "sessionSourceMedium",
              "string_filter": { "match_type": 1, "value": "(direct) / (none)", "case_sensitive": false }
            }
          },
          {
            "filter": {
              "field_name": "operatingSystem",
              "string_filter": { "match_type": 1, "value": "Windows", "case_sensitive": false }
            }
          },
          {
            "filter": {
              "field_name": "country",
              "in_list_filter": { "values": ["Singapore", "China"], "case_sensitive": false }
            }
          }
        ]
      }
    }
  }
}
```

**Expected result:** 得到与 [2026-W51-status-report.md](../reports/2026-W51-status-report.md) 同口径的 `engagedSessions`、`engagementRate` 与总有效互动时长对比。  
**If it fails:** 若出现其他国家/OS 爆发性 0 秒 `(direct)` 流量，先跑一次 `sessionSourceMedium == "(direct) / (none)"` 按 `country` + `operatingSystem` 分组，确认是否需更新排除列表。

---

### Step 2: 渠道与自然搜索落地页明细（Weekly — 5 分钟）

1. **按渠道看有效互动**：`dimensions: ["sessionSourceMedium"]`，`metrics: ["sessions", "engagedSessions", "activeUsers", "screenPageViews", "averageSessionDuration", "engagementRate"]`，按 `engagedSessions` 降序。
2. **自然搜索专项检查**：`dimension_filter` 限定 `sessionSourceMedium` 包含 `google / organic` 或 `bing`，`dimensions: ["landingPage"]`，关注搜索落地页与平均停留时长。
3. **Top 有效文章**：`dimensions: ["pagePath", "pageTitle"]`，按 `engagedSessions` 降序取前 15 行（顺带扫描是否有新增 `404: Page not found` 标题页面）。

---

### Step 3: 核查最近 CI 发布与外链巡检（Weekly — 3 分钟）

```bash
/opt/homebrew/bin/gh run list --workflow=pages-deploy.yml --limit 5
/opt/homebrew/bin/gh run list --workflow=maintenance.yml --limit 3
```

**Expected result:** 确认新文章部署后是否有 `403` Indexing 告警或翻译失败新增。

---

### Step 4: 月度内链拓扑与全量结构复盘（Monthly — 20 分钟）

每月 20 日 `maintenance.yml` 运行后，执行全站只读预检与内链排查：

```bash
python3 tools/ops-preflight.py --all --skip-remote
```

重点检查：
1. 近 30 天新增文章是否仍有 `in = 0` 孤岛；
2. Top 3 流量入口文章是否已顺畅导流至最新深度文；
3. GA4 是否出现高频 `404` 旧链接需要重定向。

---

### Step 5: 使用 `/schedule` 配置每周自动简报（可选自动化）

如需将 Step 1–3 自动化为每周一上午 09:00（北京时间）执行的后台定时任务，可在对话中向用户推荐使用 `/schedule`（或触发 `automation` 技能），设定如下目标指令：

> *每周一 09:00（Asia/Shanghai）调用 `google-analytics` MCP（Property `520868686`）按 `docs/operations/runbooks/monthly-seo-and-ga-review.md` 的去噪过滤条件拉取近 30 天与前 30 天对比数据，检查近 7 天 `gh run list`，并在 `docs/operations/reports/` 生成本周 `YYYY-WXX-status-report.md` 简报草案。*

---

## Verification

- [ ] 本周去噪简报已生成或关键 KPI 变动已记录（关注 `engagedSessions`、`google / organic` 会话数、Top 文章跳出率）
- [ ] 无未察觉的 CI 静默失败或异常 404 流量激增

---

## Troubleshooting

| 症状 | 可能原因 | 处置方式 |
| --- | --- | --- |
| 去噪后 `(direct)` 仍出现大量 0 秒会话 | 爬虫切换了出口地区（如日本/德国）或 UA（Linux/Android） | 对 `(direct)` 按 `country + operatingSystem` 重跑，识别新 0 参与度集群后更新过滤条件 |
| Google Search Console / GA 自然搜索数字长期低迷 | 新文尚未被索引，或存在 Indexing API 403 | 核查 GCP Indexing API 状态与 `https://rbbtsn0w.me/sitemap.xml` 收录覆盖 |

---

## History

| Date | Run By | Notes |
| --- | --- | --- |
| 2026-12-17 | Antigravity | 首版建立；固化 Property `520868686` 去噪过滤条件 JSON 与 `/schedule` 模板 |
