# Vendor Review: 边缘加速/Bot 过滤 (Cloudflare Free) 与翻译/索引外部依赖评估

**Date:** 2026-12-17 | **Type:** Architecture & Infrastructure Evaluation  
**Scope:** `rbbtsn0w.me` 边缘层（Cloudflare Free vs. 直连 GitHub Pages）、GAS 翻译代理（Google Apps Script）、Google Indexing API

---

## Summary

基于近 30 天 GA4 审计（`937` 次来自新加坡/中国 Windows 的 0 参与度爬虫会话占全站 `77.4%`）及 GitHub Actions 实测日志（Google Indexing API 每次返回 `403`、GAS 翻译连续 `8` 篇 `inline markers` 失败），建议：**① 推进将 `rbbtsn0w.me` DNS 托管并开启 Cloudflare Free 橙云代理（`Full (strict)` SSL）**，以零现金成本清洗边缘 Bot 流量并提供不依赖客户端 JS 的独立访问对照；**② 放弃将 Google Indexing API 作为关键收录路径**（官方仅适用于 `JobPosting` / `BroadcastEvent` 且当前 GCP 项目未启用），回归 Google Search Console + Sitemap 自动索引；**③ 将 GAS 翻译代理降级为非关键增量能力，中期评估由 GitHub Actions 或本地脚本直接调用标准 LLM/翻译 API 替代**。

---

## Part A: Cloudflare Free 边缘层评估（对比：直连 GitHub Pages）

### 1. Cost Analysis (3-Year TCO)

| 成本项 | 直连 GitHub Pages (现状) | Cloudflare Free 代理方案 | 备注 |
| --- | ---: | ---: | --- |
| 订阅 / 流量费 | \$0 | \$0 | Cloudflare Free 含不限带宽基础 CDN、DDoS 防护、Bot Fight Mode 与 Web Analytics |
| 实施与切换耗时 | \$0 | ~1.5 小时（一次性） | 修改域名 NS、校验 A/CNAME 记录与 SSL 模式 |
| 日常运维成本 | 低（但每周需额外去噪 GA4 流量） | 极低 | 减少 GA4 人工过滤心智负担 |
| 退出成本 | 无 | 极低（分钟级） | 将 DNS 记录切回灰云（DNS Only）或迁回原 DNS 服务商即可 |
| **Year 1 / 3-Year 现金成本** | **\$0 / \$0** | **\$0 / \$0** | 纯工程时间投入，无额外账单 |

### 2. Risk Assessment (Cloudflare + GitHub Pages 兼容注意点)

| Risk | Likelihood | Impact | Mitigation & Technical Guardrail |
| --- | :---: | :---: | --- |
| **SSL/TLS 循环重定向或证书签发冲突** | Medium | High | 1. 启用 Cloudflare Proxy（橙云）前先确认 GitHub Pages 已保留有效证书，或将 Cloudflare SSL/TLS 模式设为 **`Full (strict)`**（严禁选 `Flexible`，否则触发无限重定向循环）；<br>2. 在 GitHub 仓库 Settings → Pages 开启 `Enforce HTTPS`；<br>3. 若 GitHub Pages 自动续期 Let's Encrypt 证书需要验证 `/.well-known/acme-challenge/`，不要设置拦截该路径的防火墙规则，或直接使用 Cloudflare Edge Certificate + Origin CA。 |
| **Apex 域名 (`rbbtsn0w.me`) 解析限制** | Medium | Medium | GitHub Pages 建议对 Apex 域名使用 `A` 记录指向官方 4 个 IP（`185.199.108–111.153`），或利用 Cloudflare 原生 **CNAME Flattening** 指向 `rbbtsn0w.github.io`；建议加配 `www.rbbtsn0w.me` 301 重定向至 `https://rbbtsn0w.me`。 |
| **Bot Fight Mode 误伤合法抓取（RSS / Googlebot / 微信预览）** | Low | Medium | 1. 仅开启基础 `Bot Fight Mode` 与标准安全级别，**避免对 `/sitemap.xml`、`/feed.xml`、`/robots.txt` 设置 JS Challenge**；<br>2. 上线后 48 小时观察 GA4 `google / organic` 与 RSS 订阅抓取状态。 |
| **静态资源缓存滞后（新文章发布后看不到更新）** | Medium | Low | 对 HTML 页面保持较短 Edge Cache TTL（或默认不缓存 HTML，仅缓存 `/assets/**` 静态资源），避免新文章/内链更新后读者命中旧页面。 |

### 3. Strengths vs. Concerns

- **Strengths**：
  - **边缘侧原生清洗爬虫**：无需等浏览器加载 GA4 JS，直接在边缘拦下或标记无头爬虫与恶意扫描，GA4 指标立刻回归干净；
  - **Cloudflare Web Analytics 交叉印证**：提供零 Cookie、服务端边缘请求级别的真实访问统计（包含未被 JS 追踪到的 RSS/爬虫比例），解决 GA4 单点观测盲区；
  - **保护 Git LFS / 源站回源突发压力**（配合静态图片缓存规则）。
- **Concerns**：
  - 需一次性的 NS 迁移与 HTTPS 握手验证窗口；若长期未设置页面缓存规则，HTML 默认不会被 Cloudflare 强缓存（对博客更新其实是好事，但 CDN 加速主要体现在静态资源与 TLS 握手）。

### 4. Recommendation: **Proceed（建议推进，安排在 `CR-001` 之后实施）**

---

## Part B: GAS 翻译代理与 Google Indexing API 锁死评估

### 1. 现状审计结论（来自实测 CI 日志）

| 外部依赖 | 当前实现 | 实测运行状况 | 供应商 / 平台锁死风险 |
| --- | --- | --- | --- |
| **Google Apps Script (GAS) 翻译代理** | `tools/translate-posts.rb` 调用 `GOOGLE_APPS_SCRIPT_URL` + `LanguageApp` | **异常**：Run `47595751099` (12-06) 与 `47731534789` (12-07) 中连续 **8 篇**文章全部 `✗ [Fail]: translation changed inline markers`，无新译文生成 | **High**：受 Google Apps Script 每日配额、302 重定向、冷启动超时及非结构化 HTML 占位符破坏限制，且完全依赖个人账号下的闭源 GAS 脚本 |
| **Google Indexing API (`v3`)** | `scripts/google_index_ping.py` 使用 `GCP_SA_KEY` | **失效**：连续两次部署均为 `NOTICE (403): Web Search Indexing API has not been used in project 79927614744 before or it is disabled` | **High (Policy Mismatch)**：Google 官方明确声明 Indexing API 仅支持 `JobPosting` / `BroadcastEvent` 结构化页面，普通技术博客即使启用也可能被限流或忽略 |

### 2. 替代方案对比与推荐

#### (1) Google Indexing API 替代路径
- **选项 A（当前做法修补）**：在 GCP 控制台启用 `indexing.googleapis.com` 并持续使用 `google_index_ping.py`。
  - *缺点*：非官方支持场景，仍可能被拒或无实质收录加速收益。
- **选项 B（推荐）**：**回归 Google Search Console (GSC) + `sitemap.xml` 自动抓取 + IndexNow（可选，覆盖 Bing）**。
  - *做法*：确保 `https://rbbtsn0w.me/sitemap.xml` 在 GSC 完成提交与索引覆盖率监控；在 `CR-001` 中先为现有脚本补上 `::warning::` 与 Job Summary 告警，由维护者决定是否启用 GCP API 或下线该步骤。

#### (2) GAS 翻译代理替代路径
- **选项 A（短期修补现状）**：检查 `tools/translate-posts.rb` 为什么近期 8 篇均触发 `translation changed inline markers`（例如中文标点、新引入的括号/代码占位符被 Google Translate 拆开），放宽或改进占位符包裹格式。
- **选项 B（中期解耦，推荐）**：将翻译能力迁移至**可本地复现、版本可控的接口**（例如复用已有 LLM API / 本地脚本在发布前生成 `assets/translations/<slug>.json`），彻底消除 CI 阶段反向 `git push origin HEAD:master` 造成的 `chore(translate)` 并发推拉冲突。

---

## Migration & Verification Checklist (若批准接入 Cloudflare)

1. 接入前记录当前 `rbbtsn0w.me` 全量 DNS 记录截图备份；
2. 迁移 DNS 至 Cloudflare，先全灰云验证解析无误后，再开启橙云 + `Full (strict)`；
3. 执行 `curl -I https://rbbtsn0w.me/` 与 `curl -I https://rbbtsn0w.me/sitemap.xml` 确认无 301 循环且返回 `200`；
4. 在 GA4 中记录切换日期注解，观察切换后 7 天 `(direct)` 异常占比下降幅度。
