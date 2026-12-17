# Vendor Review — Cloudflare 边缘代理、Google 索引与 GAS 翻译

**Date:** 2026-12-17 | **Type:** Architecture & Infrastructure Evaluation

## Summary

- **Cloudflare** 已托管 `rbbtsn0w.me` 的权威 DNS，根域直连 GitHub Pages。维持 DNS Only（灰云），暂缓开启橙云代理和 Bot Fight Mode。
- **Google 索引**改用 Search Console 和 `sitemap.xml`。确认 Search Console 成功读取 Sitemap 后，从部署流程移除 Google Indexing API 通知。
- **GAS 翻译**先修复 CI 失败计数，再用一篇已知失败的文章复现并记录行内标记变化。拿到单篇证据后再判断是否需要调整翻译接口。实施和验收见 [CR-001](change-requests/CR-001-ci-observability-hardening.md)。

## Part A — Cloudflare 边缘代理

### 当前状态与证据

- 公共 DNS 查询返回 Cloudflare 权威服务器 `amanda.ns.cloudflare.com`、`jerry.ns.cloudflare.com`。根域 A 和 AAAA 记录指向 GitHub Pages，首页、`/sitemap.xml`、`/feed.xml` 和 `/robots.txt` 直连返回 HTTP 200。
- GA4 在近 30 天记录到 937 次来自新加坡或中国、使用 Windows 的零互动直接会话，占原始会话的 77.4%。可以用这组特征单独观察疑似自动流量。是否经过本站源站、启用代理后可过滤多少，现有数据尚无法确认。 [W51 周报](reports/2026-W51-status-report.md#key-metrics)
- Cloudflare Web Analytics 通过浏览器 JavaScript 采集。若今后需要比较无需客户端 JavaScript 的边缘 HTTP 请求量，可查 Zone Analytics，并按请求口径解读。 [Cloudflare Web Analytics](https://developers.cloudflare.com/web-analytics/get-started/) · [Zone Analytics](https://developers.cloudflare.com/analytics/account-and-zone-analytics/zone-analytics/)

### 成本与风险

| 考量 | 维持直连 GitHub Pages | 以后开启 Cloudflare Free 代理 |
| --- | --- | --- |
| 订阅与实施成本 | 无新增订阅或切换工作 | Free 计划无新增订阅费，需要投入 HTTPS、缓存和抓取验证时间 |
| HTTPS 与回退 | 使用 GitHub Pages 管理的证书 | 先确认 Pages 证书有效，再使用 `Full (strict)`。代理出问题时可将网站记录切回 DNS Only |
| 抓取和订阅 | 沿用已验证的 Sitemap 与 RSS 访问路径 | 免费版 Bot Fight Mode 无法用 WAF 规则对单独路径设置例外，可能影响订阅器和其他自动客户端 |
| 缓存与观测 | 沿用 GitHub Pages 的发布与缓存行为 | 可评估静态资源缓存和边缘请求数据，同时验证新文章上线延迟 |

**决定：暂缓橙云。** 若以后因缓存或边缘观测需要重新评估，先在 Bot Fight Mode 关闭时验证首页、新文章、Sitemap、RSS、`robots.txt` 和微信预览，再单独评估爬虫策略。以 Pages 托管证书作为 `Full (strict)` 的源站证书。 [GitHub Pages HTTPS](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/troubleshooting-custom-domains-and-github-pages#https-errors) · [Cloudflare Bot Fight Mode](https://developers.cloudflare.com/bots/get-started/bot-fight-mode/)

## Part B — Google 索引与 GAS 翻译

### Google 索引

部署日志记录了 Indexing API 的 `403`。Google 将该 API 限定于含 `JobPosting` 或嵌在 `VideoObject` 中的 `BroadcastEvent` 页面，本站技术文章采用 Search Console 和 Sitemap。 [部署日志](https://github.com/RbBtSn0w/rbbtsn0w.github.io/actions/runs/47595751099) · [Indexing API 适用范围](https://developers.google.com/search/apis/indexing-api/v3/quickstart)

本次现网核验确认 `/sitemap.xml` 返回可解析 XML，含 333 个本站 HTTPS URL，`/robots.txt` 已指向该 Sitemap。Search Console 的提交、读取和页面收录状态仍待确认。以 Search Console 的 Sitemap 读取状态验收切换，以页面索引报告和 URL 检查跟踪代表性新文。提交 Sitemap 可帮助发现页面，抓取和收录仍由 Google 决定。 [Google Sitemap 指南](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)

### GAS 翻译

12 月 6 日和 7 日的 CI 日志中，同一批 8 篇文章均报 `translation changed inline markers`。脚本在响应的标记序列与请求不一致时拒绝写入译文。具体变化发生在哪个翻译单元及哪个环节，仍待复现。 [12 月 6 日运行](https://github.com/RbBtSn0w/rbbtsn0w.github.io/actions/runs/47595751099) · [12 月 7 日运行](https://github.com/RbBtSn0w/rbbtsn0w.github.io/actions/runs/47731534789)

先验收 CI 对标准错误的采集与计数，再用《SwiftUI 三位创始人的幕后坦白》做单篇复现。比较发给 GAS 的输入、原始响应和 Ruby 校验结果，保留现有标记校验及失败时的旧译文。供应商调整等复现结论明确后再评估。 [CR-001 翻译实施计划](change-requests/CR-001-ci-observability-hardening.md#1-修复翻译计数再复现一篇失败文章)
