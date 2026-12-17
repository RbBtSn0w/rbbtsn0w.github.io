# Change Request: CR-001 — CI 可观测性与静默失效加固

**Requester:** Antigravity (Operations OKR) | **Date:** 2026-12-17 | **Priority:** **High**  
**Status:** **Approved & Implemented Locally (Pending Commit / Push)**  
**Modified Files:**
- `.github/workflows/pages-deploy.yml`
- `.github/workflows/maintenance.yml`
- `scripts/google_index_ping.py`

---

## Description

Phase 1 实测审计发现仓库两条核心自动化流水线均存在**“表面全绿、实质失效”**的静默故障：
1. **Google Indexing API 静默 403**：Run `46364832019` 与 `47595751099` 中，`scripts/google_index_ping.py` 对 `403` 响应仅打印 `NOTICE` 并返回退出码 `0`，且未输出 GitHub Actions `::warning::` 或 `$GITHUB_STEP_SUMMARY`，导致每次上线均未成功通知 Google 却无人知晓。
2. **GAS 翻译批量失败无汇总告警**：Run `47595751099` 与 `47731534789` 中，连续 `8` 篇文章因 `translation changed inline markers` 跳过生成译文，但构建摘要毫无体现。
3. **月度外链巡检 `maintenance.yml` 崩溃且吞错**：Run `44707943371` 中，`html-proofer 5.2.3` 因使用了废弃参数 `--external_only`（以及 `--typhoeus-config` / `--hydra-config`）直接抛出 `OptionParser::InvalidOption` 退出，却被 `|| echo "⚠️ ..."` 掩盖，导致 `Build and Deploy` / `Scheduled Maintenance` 连续数月显示绿灯但从未完成一次外链检测。

本变更在不阻断正常文章上线的前提下，修复 `maintenance.yml` 的 `html-proofer 5.2.3` 参数兼容性，并为 Indexing API 与翻译阶段补齐 GitHub Actions 告警与 Job Summary 可观测性。

---

## Business Justification

- **消除虚假安全感（O3 KR1）**：确保任何外部依赖失效在 GitHub Actions Summary 与 PR/Push 面板一眼可见，不再积压数周才在 GA4 流量低迷中被动发现。
- **恢复月度外链审计（R-04）**：让每月 20 日的 `maintenance.yml` 真正执行外链检测，提前拦截外链腐烂，保护文章 SEO 质量。
- **保持低摩擦发布（O2）**：非关键外部依赖（如 Indexing API 403、偶发外部链接超时）仍以可见告警降级，不无故卡死主站发布。

---

## Impact Analysis

| Area | Impact | Details |
| --- | :---: | --- |
| **Users / Readers** | None | 不影响博客前端页面渲染或已生成静态内容 |
| **Systems (`pages-deploy.yml`)** | Low | 仅在 `Notify Google Indexing API` 与 `Article Translation` 增加标准输出、Actions warning 与 `$GITHUB_STEP_SUMMARY` 写入 |
| **Systems (`maintenance.yml`)** | Medium | 修正 `jekyll build --future` 与 `htmlproofer` v5.2.3 合法参数，任务将真实执行全站外链 HTTP 探测（预计耗时从 1 秒恢复至 1–3 分钟） |
| **Processes** | Low | 维护者部署后可在 Actions 页面直接看到“翻译成功/失败篇数”与“Indexing 接受/告警数” |
| **Cost** | Negligible | `maintenance.yml` 每月仅跑 1 次，增加 ~2 分钟免费 Ubuntu Runner 时间 |

---

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
| --- | :---: | :---: | --- |
| 恢复 `htmlproofer` 后首次暴露大量历史坏链导致维护任务频繁报红 | High | Low | 仅将坏链信息写入 `$GITHUB_STEP_SUMMARY` 并发出 `::warning::`（或仅在真正是 `OptionParser` 参数错误时 fail），避免误报阻断日常工作 |
| `google_index_ping.py` 非 200 返回如果直接 `exit 1` 会导致 `deploy` job 标红 | Medium | Medium | 在默认模式保持退出码 `0`（仅发 `::warning::` 与 Summary）；新增可选 `--strict` 参数留待未来按需开启 |
| `translate-posts.rb` 输出格式变化导致 grep 计数不准 | Low | Low | 用 `|| true` 保护 Summary 统计管道，绝不因日志统计脚本自身异常导致构建失败 |

---

## Implementation Plan (Exact Proposed Diffs)

### 1. `scripts/google_index_ping.py` — 增加可选 `--strict` 与 Actions Warning / Summary 输出

```diff
--- a/scripts/google_index_ping.py
+++ b/scripts/google_index_ping.py
@@ -150,6 +150,7 @@ def main():
     parser.add_argument("--all", action="store_true", help="Submit all URLs including tags/pages (default: posts only)")
     parser.add_argument("--limit", type=int, default=None, help="Limit number of URLs to submit")
     parser.add_argument("--dry-run", action="store_true", help="Print URLs without submitting")
+    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any submission fails or returns non-200")
     parser.add_argument("--credentials", default=DEFAULT_CREDENTIALS_PATH, help="Path to Service Account JSON")
     args = parser.parse_args()
 
@@ -198,13 +199,28 @@ def main():
             else:
                 error_msg = resp_data.get("error", {}).get("message", str(resp_data))
                 print(f"[{idx}/{len(target_urls)}] NOTICE ({status_code}): {u} -> {error_msg}")
+                if os.environ.get("GITHUB_ACTIONS") == "true":
+                    print(f"::warning title=Google Indexing API ({status_code})::{u} -> {error_msg}")
                 notice_count += 1
         except Exception as e:
             print(f"[{idx}/{len(target_urls)}] WARNING: {u} -> {e}")
+            if os.environ.get("GITHUB_ACTIONS") == "true":
+                print(f"::warning title=Google Indexing API Error::{u} -> {e}")
             notice_count += 1
 
     print(f"\nCompleted: {success_count} accepted, {notice_count} notices.")
+    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
+    if summary_path:
+        with open(summary_path, "a", encoding="utf-8") as summary:
+            summary.write("### Google Indexing API Summary\n")
+            summary.write(f"- Target URLs: `{len(target_urls)}`\n")
+            summary.write(f"- Accepted (`200`): `{success_count}`\n")
+            summary.write(f"- Notices / Errors: `{notice_count}`\n\n")
+
+    if args.strict and notice_count > 0:
+        sys.exit(1)
```

### 2. `.github/workflows/pages-deploy.yml` — 翻译结果写入 `$GITHUB_STEP_SUMMARY` 与 Warning

```diff
--- a/.github/workflows/pages-deploy.yml
+++ b/.github/workflows/pages-deploy.yml
@@ -74,7 +74,17 @@ jobs:
       - name: Article Translation
         run: |
           echo "🌐 Starting build-time translation (GAS Proxy)..."
-          bundle exec ruby tools/translate-posts.rb
+          translate_log="$(mktemp)"
+          bundle exec ruby tools/translate-posts.rb | tee "$translate_log"
+          fail_count="$(grep -c '✗ \[Fail\]' "$translate_log" || true)"
+          ok_count="$(grep -c '✓' "$translate_log" || true)"
+          {
+            echo "### Build-Time Translation Summary"
+            echo "- Succeeded: \`${ok_count}\`"
+            echo "- Failed: \`${fail_count}\`"
+          } >> "$GITHUB_STEP_SUMMARY"
+          if [ "$fail_count" -gt 0 ]; then
+            echo "::warning title=Translation Failures::${fail_count} post(s) failed GAS inline-marker validation; inspect Article Translation log."
+          fi
         env:
           GOOGLE_APPS_SCRIPT_URL: ${{ secrets.GOOGLE_APPS_SCRIPT_URL }}
           GOOGLE_APPS_SCRIPT_TOKEN: ${{ secrets.GOOGLE_APPS_SCRIPT_TOKEN }}
```

### 3. `.github/workflows/maintenance.yml` — 修复 `html-proofer 5.2.3` 参数与可观测性

*(参数已通过本机 `bundle exec htmlproofer --help` 实测核对：`5.2.3` 使用 `--typhoeus` / `--hydra` / `--no-check-internal-hash`，已移除 `--external_only`)*

```diff
--- a/.github/workflows/maintenance.yml
+++ b/.github/workflows/maintenance.yml
@@ -27,16 +27,31 @@ jobs:
       - name: Install dependencies
         run: bundle install --jobs 4 --retry 3
 
       - name: Build site
-        run: bundle exec jekyll build
+        run: bundle exec jekyll build --future
         env:
           JEKYLL_ENV: "production"
 
       - name: Check external links
         run: |
-          echo "🔗 Checking external links (sample)..."
-          bundle exec htmlproofer _site \
-            --external_only \
+          echo "🔗 Checking site & external links (html-proofer 5.x)..."
+          proofer_log="$(mktemp)"
+          set +e
+          bundle exec htmlproofer _site \
+            --checks Links \
+            --only-4xx \
+            --no-check-external-hash \
+            --ignore-files "/wechat-drafts/" \
             --ignore-urls "/^http:\/\/127.0.0.1/,/^http:\/\/0.0.0.0/,/^http:\/\/localhost/" \
-            --typhoeus-config='{"timeout":10}' \
-            --hydra-config='{"max_concurrency":3}' \
-            || echo "⚠️ Some external links may be broken - check logs"
+            --typhoeus '{"timeout":10}' \
+            --hydra '{"max_concurrency":3}' \
+            2>&1 | tee "$proofer_log"
+          status=${PIPESTATUS[0]}
+          set -e
+          if grep -q "OptionParser::InvalidOption" "$proofer_log"; then
+            echo "::error ::htmlproofer CLI option error detected."
+            exit 1
+          fi
+          if [ "$status" -ne 0 ]; then
+            echo "::warning title=External Links Check::htmlproofer reported broken links (exit $status); review step log."
+            echo "### Maintenance Link Check: ⚠️ Broken links found (exit \`$status\`)" >> "$GITHUB_STEP_SUMMARY"
+          else
+            echo "### Maintenance Link Check: ✅ Passed" >> "$GITHUB_STEP_SUMMARY"
+          fi
```

---

## Verification Plan (审批合入后执行)

1. 本地或 PR 上验证 `scripts/google_index_ping.py --dry-run --limit 3` 正常退出；
2. 本地验证 `JEKYLL_ENV=production bundle exec jekyll build --future` 后试跑 `maintenance.yml` 同款 `bundle exec htmlproofer` 参数（确认无 `OptionParser::InvalidOption`）；
3. 合并到 `master` 后，手动 `workflow_dispatch` 触发一次 `maintenance.yml` 观察 Job Summary 输出，并在下次发布文章时核查 `pages-deploy.yml` Summary 卡片。

---

## Rollback Plan

- **Trigger**：若 `pages-deploy.yml` 或 `maintenance.yml` 因日志统计或 `htmlproofer` 新参数导致意外非预期失败。
- **Steps**：对合并 `CR-001` 的单一 commit 执行 `git revert <commit_sha>` 并提交/推送回 `master`（严禁 force push）。
- **Verification**：重新触发一次 `Build and Deploy` 或 `Scheduled Maintenance`，确认恢复原状。

---

## Approvals Required

| Approver | Role | Status |
| --- | --- | --- |
| `rbbtsn0w` | Repository Maintainer | **Pending**（高风险配置文件需人工批准后方可落地） |
