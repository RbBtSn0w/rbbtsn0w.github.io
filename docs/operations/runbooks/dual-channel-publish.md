# Runbook: 双端发布标准作业程序 (Dual-Channel Publish SOP)

**Owner:** Maintainer (`rbbtsn0w`) | **Frequency:** Per Release / As Needed (目标端到端操作 ≤ 15 分钟)  
**Last Updated:** 2026-12-17 | **Last Run:** 2026-12-17

---

## Purpose

规范“本地完稿 → 一键预检 → 规范博客上线 → 微信公众号草稿同步”的 15 分钟标准交付流程，消除跨仓库手工切换导致的封面遗漏、远端翻译冲突、`JEKYLL_ENV` 构建失真与微信公众号永久素材配额浪费。

---

## Prerequisites

- [ ] **Ruby / Jekyll 环境**：`rbenv` 已激活 Ruby `3.2.x`（参见 `.ruby-version`），本地已运行 `bundle install`。
- [ ] **Python 3 & Git LFS**：`python3`（≥ 3.10）与 `git-lfs` 可用；新增媒体位于 `assets/img/post/<slug>/`。
- [ ] **规范文稿**：正文章节符合 `_posts/YYYY-MM-DD-<slug>.md` 命名，无正文 `#` H1，存在 Mermaid 时 frontmatter 含 `mermaid: true`。
- [ ] **微信侧工具**（仅双端同步时）：`wechat-pub` CLI（`@rbbtsn0w/wechat-publisher`）已安装并配置目标公众号凭证。

---

## Procedure

### Step 1: 同步远端翻译增量（防 push 冲突）

```bash
git status -sb
git pull --ff-only origin master
```

**Expected result:** 工作区仅含本次待发布改动；若远端存在 CI 自动提交的 `chore(translate): update translation deltas [skip ci]`，快进合入本地。  
**If it fails:** 若 `git pull --ff-only` 提示分叉，严禁 `git rebase` 已发历史；按 [deploy-and-translation-recovery.md](./deploy-and-translation-recovery.md) 的冲突恢复步骤处理。

---

### Step 2: 生产环境构建与一键前检

```bash
python3 tools/ops-preflight.py --build
```

*(若刚刚已完成过 `JEKYLL_ENV=production bundle exec jekyll build --future`，可直接运行 `python3 tools/ops-preflight.py` 跳过重复构建，约 2 秒完成。)*

**Expected result:**
- `[1/5]` Git & Remote Sync 无 `ahead/behind` 冲突警告；
- `[2/5]` 封面存在且匹配 `.gitattributes` 的 Git LFS 规则（单图 ≤ 2 MiB）；
- `[3/5]` 所有变更 `_posts/*.md` 全部输出 `PASS`（调用 `prepublish_check.py`）；
- `[4/5]` `check-static-assets.py` 输出 `PASS: ...`（无外部 CDN 依赖）；
- `[5/5]` 输出匹配的 `wechat-pub ... --dry-run` 只读命令；
- 最终汇总 `Errors: 0` 与 `RESULT: PASS`。

**If it fails:**
- 若报 `External theme dependency: https://cdn.jsdelivr.net/...`：说明 `_site/` 是用 `JEKYLL_ENV=development` 构建的，加 `--build` 重跑即可。
- 若报 `prepublish_check.py` 失败：按报错修正 frontmatter（如缺失 `description`、`mermaid: true` 或正文含 `# H1`）。

---

### Step 3: 提交并推送规范博客（Canonical Source of Truth）

```bash
git status
git add _posts/YYYY-MM-DD-<slug>.md assets/img/post/<slug>/
git commit -m "feat(post): publish <slug>"
git push origin master
```

**Expected result:** 触发 GitHub Actions `Build and Deploy`（`pages-deploy.yml`），约 2–4 分钟完成构建、HTMLProofer 校验与 GitHub Pages 上线。  
**If it fails:** 立即执行 `gh run list --workflow=pages-deploy.yml --limit 3` 定位失败 job，转入 [deploy-and-translation-recovery.md](./deploy-and-translation-recovery.md)。

---

### Step 4: 验证线上可用性与索引状态

```bash
/opt/homebrew/bin/gh run watch --exit-status
curl -I -s "https://rbbtsn0w.me/posts/<slug>/" | head -n 5
```

**Expected result:** `Build and Deploy` 全绿且线上 URL 返回 `HTTP/2 200`。  
**If it fails:** 若 Pages 返回 `404`，检查文章 `date` 是否大于当前 UTC/北京时间（未来日期需等待对应时间或手动重新触发 deploy）。

---

### Step 5: 微信公众号草稿预检与同步（Downstream Projection）

1. **必须先执行只读 `--dry-run` 门禁**（零永久素材配额消耗）：
   ```bash
   # 长文适配版（单文件 Markdown）
   wechat-pub sync "wechat-drafts/articles/<article-file>.md" --dry-run

   # 或卡片目录版
   wechat-pub publish-dir "wechat-drafts/cards/<card-dir>" --dry-run
   ```
2. **确认无 `[TODO]` / `local://` / 封面比例异常后，正式写入微信草稿箱**：
   ```bash
   wechat-pub sync "wechat-drafts/articles/<article-file>.md"
   # 或
   wechat-pub publish-dir "wechat-drafts/cards/<card-dir>"
   ```

**Expected result:** 终端返回草稿 `media_id` 与成功确认；文章在公众号后台「草稿箱」可见，外链已自动降级为微信兼容脚注/样式文本，Mermaid 已由 Kroki 渲染为高清图片。  
**If it fails:** 停止重试真实写入，先检查错误码与 `.temp/resource-cache-v2/` 状态；确保先通过 `--dry-run` 再重试，避免重复占用永久素材配额。

---

## Verification

- [ ] `python3 tools/ops-preflight.py` 退出码 `0`
- [ ] `https://rbbtsn0w.me/posts/<slug>/` 返回 `200` 且内链可跳转
- [ ] 微信后台草稿箱预览排版、封面（2.35:1）与代码/Mermaid 图表无误

---

## Troubleshooting & Rollback

| 场景 / 症状 | 原因 | 修复 / 回退动作 |
| --- | --- | --- |
| 推送被拒 `rejected (fetch first)` | 远端已有 CI 自动推送的 `chore(translate)` 提交 | 先执行 `git pull --ff-only origin master`，再 `git push origin master` |
| 线上新文内部链接返回 404 | 引用了同一批未同步推送的新文章 | 确认关联 `_posts/` 文件已全部 `git add` 并推送；必要时临时移除未发文章链接再推 |
| 线上误发需紧急下线文章 | 错发草稿或内容存在严重事实错误 | 1. 博客侧用新提交 `git revert <commit>`（严禁 `git push --force`）；<br>2. 微信侧在公众号后台草稿箱直接删除对应草稿 |
| `wechat-pub` 报占位符校验失败 | 存在未处理的 `[TODO]` 或 `local://` | 按提示补全文件并用 `--dry-run` 验证通过后再执行无 `--dry-run` 同步 |

---

## Escalation

| Situation | Contact | Method |
| --- | --- | --- |
| GitHub Pages 部署连续失败 / 权限 Token 过期 | Maintainer (`rbbtsn0w`) | GitHub Actions Secrets (`APP_ID` / `APP_PRIVATE_KEY`) 核查 |
| 微信公众号 API Token / IP 白名单拦截 | Maintainer (`rbbtsn0w`) | 微信公众平台后台 → 设置与开发 → 基本配置 |

---

## History

| Date | Run By | Notes |
| --- | --- | --- |
| 2026-12-17 | Antigravity | 首版固化；结合 `ops-preflight.py` 与 `JEKYLL_ENV=production` 构建规范建立 15 分钟 SOP |
| 2026-12-17 | Antigravity | 线上实战验收：推送 3 篇 12 月新文、6 篇内链更新及 5 篇重复 H1 修复（`pages-deploy` Run `50020581144`、`maintenance` Run `50020613282`）；3 篇新文与 `/sitemap.xml` 均返回 HTTP 200；对应 3 篇微信适配稿已完成 `--dry-run` 预检（真实草稿箱写入待确认） |
