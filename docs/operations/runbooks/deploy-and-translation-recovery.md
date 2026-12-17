# Runbook: 部署、翻译与索引异常恢复手册 (Deploy & Translation Recovery)

**Owner:** Maintainer (`rbbtsn0w`) | **Frequency:** On Incident / As Needed  
**Last Updated:** 2026-12-17 | **Last Run:** 2026-12-17

---

## Purpose

提供针对本仓库 4 类高频基础设施异常的标准排障与恢复指令：
1. `chore(translate)` 回推引发的 Git 推送冲突；
2. GAS 翻译代理（`tools/translate-posts.rb`）`inline markers` 失败；
3. Google Indexing API（`scripts/google_index_ping.py`）HTTP 403/静默跳过补报；
4. Git LFS 配额/对象指针异常与 `maintenance.yml` 外链校验故障。

---

## Prerequisites

- [ ] 本机已安装 `/opt/homebrew/bin/gh` 并完成登录认证（`gh auth status`）。
- [ ] 已安装 `git-lfs`（`git lfs version`）与 Python `3.10+`。
- [ ] **严禁**对 `master` 分支执行 `git push --force`、`git reset --hard` 或修改已发布历史提交（`AGENTS.md` Law 4）。

---

## Procedure

### 场景 A：远端 `chore(translate)` 领先导致的推送冲突

```bash
git fetch origin master
git log --oneline HEAD..origin/master
git pull --ff-only origin master
```

**Expected result:** 若本地无未合入冲突，直接快进合入远端翻译提交。  
**If it fails:** 若本地已有未推送的提交且与远端翻译不在同一文件（本地改 `_posts/`，远端改 `assets/translations/`），执行：
```bash
git merge --no-ff origin/master -m "chore: merge remote translation deltas"
git push origin master
```
*(若只是尚未提交的本地修改，先 `git stash push -m "wip"` → `git pull --ff-only origin master` → `git stash pop`)*

---

### 场景 B：GAS 翻译代理报 `translation changed inline markers` 失败

**诊断命令（查看最近一次部署日志中的翻译状态）：**
```bash
RUN_ID=$(/opt/homebrew/bin/gh run list --workflow=pages-deploy.yml --limit 1 --json databaseId -q '.[0].databaseId')
/opt/homebrew/bin/gh run view "$RUN_ID" --log | grep -E "Starting build-time|✗ \[Fail\]|✓|No translation changes"
```

**Expected result:** 列出具体失败的文件名与原因（当前实测 `2026-11-14` 至 `2026-12-06` 多篇因内联占位符校验失败被跳过）。  
**恢复/降级步骤：**
1. 检查对应文章中是否存在非标准行内 HTML、Liquid `{% raw %}` 或嵌套反引号导致 `translate-posts.rb` 保护占位符被翻译引擎改写；
2. 本地验证单篇转换上下文解析（不请求远端）：
   ```bash
   bundle exec ruby tools/test-translation-context.rb
   node tools/test-translation-mermaid.js
   ```
3. 注意：单篇翻译失败不会阻断英文主站/中文主站部署，但会导致 `assets/translations/<slug>.json` 缺失英文版。

---

### 场景 C：Google Indexing API 返回 403 或手动补报

**诊断命令：**
```bash
RUN_ID=$(/opt/homebrew/bin/gh run list --workflow=pages-deploy.yml --limit 1 --json databaseId -q '.[0].databaseId')
/opt/homebrew/bin/gh run view "$RUN_ID" --log | grep -E "Discovered|Submitting|OK \(200\)|NOTICE|WARNING|Completed:"
```

**Expected result:** 若工作正常应看到 `OK (200)`；若看到 `NOTICE (403): Web Search Indexing API has not been used in project 79927614744 before or it is disabled`，说明 GCP 项目未启用 API。  
**手动演练与补报命令：**
```bash
# 1. 先以只读 dry-run 确认从线上 sitemap 提取的帖子 URL 列表
python3 scripts/google_index_ping.py --dry-run --limit 10

# 2. 在 GCP 控制台启用 indexing.googleapis.com（或确认本地凭证 ~/.config/gcp/ga-sa.json）后补报最近 5 篇
python3 scripts/google_index_ping.py --limit 5
```

---

### 场景 D：Git LFS 指针异常或本地媒体未入 LFS

**诊断命令：**
```bash
git lfs status
git lfs fsck
```

**Expected result:** `Git LFS fsck` 无损坏指针对象；所有 `assets/img/post/**` 下图片均由 LFS 追踪。  
**If it fails:** 若发现某张图片误以普通 Git blob 提交（未经过 LFS）：
```bash
git lfs track "assets/img/post/**"
# 仅针对尚未推送的本地新文件：取消暂存后重新 add，使 .gitattributes filter=lfs 生效
git rm --cached assets/img/post/<slug>/*
git add .gitattributes assets/img/post/<slug>/
```

---

## Verification

- [ ] `git status -sb` 与 `origin/master` 同步且无分叉冲突
- [ ] `python3 tools/ops-preflight.py` 输出 `RESULT: PASS`
- [ ] 最近一次 `pages-deploy.yml` 构建产物可在 `https://rbbtsn0w.me` 正常访问

---

## Troubleshooting

| 症状 | 根因 | 快速处置 |
| --- | --- | --- |
| `maintenance.yml` 日志报 `bundler: failed to load command: htmlproofer` | Runner 默认未带 `:test` 组或命令上下文未命中 | 本地先用 `JEKYLL_ENV=production bundle exec jekyll build --future && bundle exec htmlproofer _site --disable-external` 兜底检查内链；服务端修复详见 `CR-001` |
| Dependabot `bundler` PR 检查连续失败 | `Gemfile.lock` 传递依赖版本冲突 | 暂不合并，按月度维护窗口在独立分支本地跑 `bundle update <gem>` + `jekyll build` 验证 |
| `actions/checkout` 报 Git LFS quota exceeded | 月度免费 LFS 带宽超限 | 暂停不必要的大图推送与频繁 PR 重跑；按 `risk-register.md` `R-06` 压缩图片或迁移静态图床 |

---

## Rollback

所有恢复步骤均以只读诊断先行；若局部合并或补报引发意外：
- 本地未推送合并提交：`git merge --abort`（合并过程中）或通过新提交回退；
- 已推送错改文章：使用 `git revert <sha>` 生成正向回退提交，绝不改写远端历史。

---

## History

| Date | Run By | Notes |
| --- | --- | --- |
| 2026-12-17 | Antigravity | 首版建立；纳入 Run `47595751099` / `44707943371` 实测故障模式与恢复命令 |
