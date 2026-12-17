# Operational Risk Register — RbBtSn0w Blog & Dual-Channel Publishing

**Last Updated:** 2026-12-17  
**Scope:** Jekyll/GitHub Pages (`rbbtsn0w.github.io`), Build-time Translation, Google Indexing, Git LFS, and WeChat Distribution (`wechat-publisher`)

---

## Risk Matrix Reference

| | Low Impact | Medium Impact | High Impact |
| --- | --- | --- | --- |
| **High Likelihood** | Medium | High | **Critical** |
| **Medium Likelihood** | Low | Medium | High |
| **Low Likelihood** | Low | Low | Medium |

---

## Active Risk Register

| ID | Risk & Description | Category | Likelihood | Impact | Risk Level | Concrete Detection Signal | Mitigation & Action Plan | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **R-01** | **Google Indexing API 静默 403 失效**<br>Run `47595751099` (12-06) 与 `46364832019` (11-30) 实测显示：GCP 项目 `79927614744` 未启用 `indexing.googleapis.com`，每次均返回 `403` 并在 `exit 0` 下绿灯结束；且该 API 官方仅针对 `JobPosting`/`BroadcastEvent`。 | Operational / Compliance | **High** | **High** | **Critical** | `pages-deploy.yml` `Notify Google Indexing API` 日志出现 `NOTICE (403)` 且 `Completed: 0 accepted` | 1. 短期（`CR-001`）：在脚本非 200 时输出 `::warning::` 与 `$GITHUB_STEP_SUMMARY` 报告，禁止静默；<br>2. 决策：决定启用项目 API 或改以 Google Search Console + Sitemap 为主信号。 | Maintainer | **Open** |
| **R-02** | **GAS 翻译代理批量 `inline markers` 失败且无告警**<br>近期 Run `47731534789` (12-07) 与 `47595751099` (12-06) 日志中，连续 8 篇文章全部 `✗ [Fail]: translation changed inline markers` 导致无译文生成、`Commit and Push Translations` 跳过，但整个 Build Job 依然返回成功。 | Operational | **High** | **Medium** | **High** | `Article Translation` 日志出现 `✗ [Fail]` 且新文章在 `assets/translations/` 无对应译文产出 | 1. 短期（`CR-001`）：统计成功/失败篇数并写入 Job Summary，出现失败时发出 GitHub Actions warning；<br>2. 中期：复核 `tools/translate-posts.rb` 内联标记保护正则或评估 LLM/本地增量翻译替代方案。 | Maintainer | **Open** |
| **R-03** | **GA4 机器扫描流量污染核心指标**<br>`(direct) / (none)` 下来自 Singapore/China Windows 桌面端的 0 参与度流量在近 30 天达 `937` 次会话（占全站 `77.4%`），拉低整站参与度至 `6.86%`、拉高跳出率至 `93.14%`。 | Operational | **High** | **Medium** | **High** | GA4 中 `(direct) / (none)` 占比 > 70% 且 `engagementRate < 5%`、`userEngagementDuration ≈ 0` | 1. 运营报表全面采用去噪口径（见 `monthly-seo-and-ga-review.md`）；<br>2. 评估在 `rbbtsn0w.me` 前启用 Cloudflare Free Bot Fight Mode 拦截无头爬虫（见 `vendor-review`）。 | Maintainer | **Open** |
| **R-04** | **`maintenance.yml` 月度外链检查静默失效**<br>Run `44707943371` (11-20) 实测在 `Check external links` 报错 `bundler: failed to load command: htmlproofer`，并被 `|| echo "⚠️ ..."` 吞掉退出码，导致月度外链巡检实际上从未跑通，存在外链腐烂盲区。 | Operational | **High** | **Medium** | **High** | `maintenance.yml` 日志出现 `bundler: failed to load command: htmlproofer` 或 1 秒内秒退 | 1. 在 `CR-001` 中检查 `maintenance.yml` 的 `Gemfile` `:test` 组安装情况（`bundle check` / 移除 `--without test` 等潜在环境差异）与 `htmlproofer` 参数兼容性（html-proofer v5 参数规范），去掉盲目吞错并输出 Job Summary。 | Maintainer | **Open** |
| **R-05** | **GAS 翻译回推 `chore(translate)` 引发本地推送冲突**<br>`pages-deploy.yml` 会在服务端自动提交 `chore(translate): update translation deltas [skip ci]` 到 `master`，若本地未先 `git pull --ff-only` 直接 `push` 会被拒。 | Operational | **Medium** | **Medium** | **Medium** | `git push` 返回 `rejected (fetch first)`，远端领先 1 个 `chore(translate)` commit | 1. 通过 `tools/ops-preflight.py` 在本地自动比对 `HEAD` 与 `origin/master` 领先/落后状态；<br>2. Runbook 强制发布前执行 `git pull --ff-only`。 | Maintainer | **Mitigated** |
| **R-06** | **Git LFS 带宽与存储配额耗尽**<br>仓库已有 `172` 个 LFS 对象（`assets/img/post/**`、`assets/translations/**`），且 `pages-deploy.yml` 每次 `push`/`PR` 均执行 `lfs: true` 全量拉取；GitHub Free 默认月度 LFS 带宽有限（1 GB/月免费额度）。 | Financial / Operational | **Medium** | **High** | **High** | GitHub Actions `Checkout` 报错 `batch response: This repository is over its data quota` 或邮件账单预警 | 1. 新封面与配图严格压缩（2.35:1 PNG/WebP 控制体积）；<br>2. 在 `ops-preflight.py` 检查大图片体积预警；<br>3. 考虑非必要历史资源清理或 CDN 托管方案。 | Maintainer | **Open** |
| **R-07** | **`wechat-publisher` 永久素材配额与缓存失步**<br>公众号永久图片素材有官方总量上限（通常 5,000–100,000 视账号类型），若未跑 `--dry-run` 预检导致草稿因占位符被拒，或 `.temp/resource-cache-v2/` 缓存丢失，会重复消耗永久素材配额。 | Operational | **Medium** | **Medium** | **Medium** | `wechat-pub` 报错 `media count limit` 或同一封面反复触发 `Uploading media` | 1. 严格执行 `wechat-publisher` 的 `--dry-run` 先行门禁；<br>2. `ops-preflight.py` 输出带 `--dry-run` 的安全命令提示；<br>3. 保留 `.temp/resource-cache-v2/` 不纳入清理误删范围。 | Maintainer | **Mitigated** |
| **R-08** | **Dependabot `bundler` 更新连续失败导致依赖老化**<br>`gh run list` 显示 `bundler in /.` 连续在 12-07 (`47726669798`) 与 12-14 (`49189294553`) 失败，安全补丁或依赖更新可能积压。 | Security / Operational | **Medium** | **Low** | **Low** | `Dependabot Updates` 工作流 `bundler` 任务连续 `failure` | 纳入月度维护窗口手动检查 `Gemfile.lock` 约束冲突并在独立分支本地验证后更新。 | Maintainer | **Open** |
| **R-09** | **旧版 URL 结构与未来日期文章断链**<br>GA4 记录 `/blog/2018/09/20/RACObserve` 触发 404；同时新文若含指向未发布新文的内链（如工作区 `2026-11-14` 指向 `2026-12-14/15` 草稿），单独推送部分文件会产生临时 404。 | Reputational / Operational | **Medium** | **Medium** | **Medium** | GA4 出现 `404: Page not found` 页面或 `htmlproofer --disable-external` 报错 | 1. 关联内链的批次文章通过 `ops-preflight.py` 检出后整批发布；<br>2. 对高频 404 历史路径可评估 `jekyll-redirect-from` 映射。 | Maintainer | **Open** |

---

## Review Cadence

- **Weekly**：结合周度 `status-report` 核查 `R-01`、`R-02`、`R-03` 状态变化。
- **Monthly**：每逢 20 日 `maintenance.yml` 运行后复核 `R-04`、`R-06`、`R-08`、`R-09`。
