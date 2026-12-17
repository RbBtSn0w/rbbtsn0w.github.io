# Change Request: CR-001 — CI 可观测性与静默失效加固

**Requester:** Antigravity (Operations OKR) | **Date:** 2026-12-17 | **Priority:** High

**Status:** 翻译计数已在本地修复并验证，真实 GAS 单篇复现待完成。

## Description

本地提交 `aaa5a18` 已加入翻译汇总、Google Indexing API 告警和外链巡检参数调整。复核发现翻译汇总仍漏读标准错误，索引方案也已调整为 Search Console 和 Sitemap。Cloudflare 已托管权威 DNS，橙云暂缓，详见 [供应商评审](../vendor-review-edge-and-indexing.md)。

| 事项 | 已有证据 | 本次调整 |
| --- | --- | --- |
| 翻译 | 12 月 6 日和 7 日，同一批 8 篇文章报 `translation changed inline markers`。本地 CI 汇总只采集标准输出，脚本通过 `warn` 将单篇失败写到标准错误 | 先修失败计数和告警，再复现一篇已知失败的文章 |
| Google 索引 | 两次部署记录 Indexing API `403`，普通技术博客采用 Sitemap 路径 | 确认 Search Console 成功读取 Sitemap，再从 Pages 部署移除 API 通知 |
| 月度外链巡检 | Run `44707943371` 使用了 html-proofer 5.2.3 已移除的参数。旧命令的回退分支掩盖了非零退出 | 验收 `aaa5a18` 中已有的参数修正及运行汇总 |

CI 需要明确报告翻译失败和巡检结果。单篇译文生成失败沿用现有降级行为，文章发布仍使用可用的静态产物。搜索发现和收录通过 Sitemap 与 Search Console 观测。

## Implementation Plan

### 1. 修复翻译计数，再复现一篇失败文章

1. 修复 `.github/workflows/pages-deploy.yml` 的 `Article Translation`。通过 `2>&1` 将 Ruby 的标准输出和标准错误一起送进 `tee`，保留管道对脚本异常退出的检测。每条 `✗ [Fail]` 计为一次失败，失败数大于零时触发 Actions warning。该标记也用于其他单篇异常，告警统一写作“翻译失败”，具体原因见逐篇日志。成功数读取脚本的 `Total translated this run:`，未配置 GAS 时报告跳过。
2. 在不调用 GAS 的测试中分别模拟一次标准错误失败、零失败、缺配置跳过和脚本异常退出，验证 Job Summary、warning 和退出行为。若现有 `tools/test-translation-context.rb` 因已审校夹具与文章摘要不匹配而提前停止，先按当前源文复核夹具，再运行完整回归。在计数和告警验收后开始单篇复现。
3. 选用 `_posts/2026-12-06-swiftui-cofounders-hybrid-stack-ai-apps.md`，以 [Run 47595751099](https://github.com/RbBtSn0w/rbbtsn0w.github.io/actions/runs/47595751099) 对应的源版本为基线。用现有 GAS 入口对该篇单独运行，诊断输出保留在本地临时目录。记录首个触发行内标记校验失败的翻译单元，以及请求标记、原始响应标记和 Ruby 校验结果。若当前接口无法复现，记录源版本、实际结果和缺失的证据。
4. 验收记录应说明失败能否复现、标记在哪一步发生变化，以及失败汇总是否正确。保持标记校验、失败保留旧译文和原文照常构建。根据证据再决定修复范围或是否评估供应商。

### 2. 切换到 Search Console 和 Sitemap

1. 维护者在 Search Console 中确认相应站点属性和 `https://rbbtsn0w.me/sitemap.xml`，按需提交并确认读取成功。公开端验收 Sitemap 返回 HTTP 200、可解析且含代表性新文的 canonical URL，同时确认 `robots.txt` 中的 Sitemap 指向。
2. 确认 Sitemap 读取成功后，从 `.github/workflows/pages-deploy.yml` 移除 `Checkout repository for indexing notification` 和 `Notify Google Indexing API`。检查其他用途后再清理脚本、凭据和旧操作手册引用。
3. 用后续一次正常发布验证 GitHub Pages 部署与公共 Sitemap 更新，并在 Search Console 用页面索引报告和 URL 检查记录代表性新文的状态。以 Sitemap 可读取、新文可供发现验收这次切换。

### 3. 验收月度外链巡检

本地提交 `aaa5a18` 已将 `.github/workflows/maintenance.yml` 改为构建 `--future` 并使用 html-proofer 5.2.3 的 `--typhoeus` 和 `--hydra` 参数。先验证本地生产构建和同款巡检命令能执行。部署后，在一次经维护者授权的手动运行或下一次计划运行中确认实际扫描、Job Summary 与告警。参数错误应使任务失败，坏链应在日志和汇总中可见。

## Risks and Rollback

| 风险 | 判定与处置 |
| --- | --- |
| 翻译计数仍与逐篇日志不符 | 用模拟标准错误的最小用例复查日志采集和统计。若新改动影响文章构建，回退翻译汇总改动，再用同一个用例验证 |
| Search Console 无法读取 Sitemap | 保留部署步骤原状，排查站点属性、HTTP 响应、XML 和 canonical URL。若切换后出现问题，修复 Sitemap 或部署，再复查 Search Console |
| 巡检命令或汇总影响计划任务 | 用同一参数复现，按需回退对应巡检改动，再核查一次执行和汇总结果 |

## Delivery Status

- **翻译计数**：本地用修改后的 `Article Translation` 步骤验证了标准错误失败、零失败、缺配置跳过和脚本异常退出。`actionlint` 与 Jekyll 生产构建通过。
- **单篇复现**：仍受阻（当前环境未设置 `GOOGLE_APPS_SCRIPT_URL` 与 `GOOGLE_APPS_SCRIPT_TOKEN`）。以 Run `47595751099` 的提交 `18a70ead` 提取文章，Ruby 生成 72 个请求单元，其中 43 个含行内标记；原样回传的模拟响应通过校验，主动改写标记的模拟响应触发历史同一错误，但真实 GAS 响应位置尚待在具备代理凭据时复现确认。
- **翻译回归**：已将 `tools/fixtures/translation-context/avfoundation-smooth-audio-ducking-mixing.json`（`source_sha256` `079aafcb...`，53 个翻译单元）与对应的 Git LFS 双语缓存 `assets/translations/avfoundation-smooth-audio-ducking-mixing.json` 对齐当前源文章并完成重构；`bundle exec ruby tools/test-translation-context.rb`（含 86 篇文章原样回传检查）、`node tools/test-translation-mermaid.js` 及 `.github/workflows/pages-deploy.yml` YAML 解析均以退出码 `0` 通过。
- **索引与巡检**：
  - **`pages-deploy.yml` 线上验收（Run `50020581144`, `success`）**：`Article Translation` 准确捕捉 stderr 并触发 `::warning title=Translation Failures::19 post(s) failed translation`（`Found: 12 modified, 7 untranslated history`，`Total translated this run: 0`）；`Notify Google Indexing API` 按预期为 14 条 `403` 输出 `::warning::`；Pages 部署完成，3 篇 12 月新文与 `/sitemap.xml` 均返回 `HTTP 200`。
  - **`maintenance.yml` 线上验收（Run `50020613282`, `success`, 1m8s）**：`html-proofer 5.2.3` 参数修复生效，真实完成 348 文件、1,270 条内链（0 报错）及 715 条外链扫描，并按设计通过 `::warning title=External Links Check::` 暴露出历史外链 403/404。
  - **已完成切换**：维护者已在 GSC 确认 `https://rbbtsn0w.me/sitemap.xml` 状态为 `Success`（347 页），现已从 `.github/workflows/pages-deploy.yml` 移除 `Checkout repository for indexing notification` 与 `Notify Google Indexing API` 步骤；`scripts/google_index_ping.py` 暂保留作历史参考。
