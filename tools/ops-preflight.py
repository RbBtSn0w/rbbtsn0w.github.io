#!/usr/bin/env python3
"""Pre-flight operational check for rbbtsn0w.github.io dual-channel publishing.

Validates:
1. Git working tree & remote origin/master sync status (detecting chore(translate) drift)
2. Post cover assets & Git LFS tracking rules
3. SEO/structural prepublish_check.py across target or all posts
4. Built _site static asset self-containment (via tools/check-static-assets.py)
5. Matching wechat-drafts entries with exact read-only `wechat-pub --dry-run` commands
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

COVER_WARN_BYTES = 2 * 1024 * 1024  # 2 MiB threshold for Git LFS bandwidth hygiene
GENERIC_SLUG_TOKENS = {
    "apple",
    "swift",
    "swiftui",
    "agent",
    "agentic",
    "macos",
    "guide",
    "architecture",
    "design",
    "practice",
    "practices",
    "workflow",
    "coding",
    "strict",
}


def find_repo_root(start: Path) -> Path:
    """Locate the Jekyll repository root containing _config.yml and _posts/."""
    for candidate in [start, *start.parents]:
        if (candidate / "_config.yml").is_file() and (candidate / "_posts").is_dir():
            return candidate
    raise RuntimeError("Could not locate repository root (_config.yml + _posts/).")


def run_cmd(
    cmd: list[str],
    cwd: Path,
    timeout: int = 120,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run a subprocess command and capture UTF-8 stdout/stderr."""
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def discover_changed_posts(repo_root: Path) -> list[Path]:
    """Return modified, staged, or untracked Markdown files under _posts/."""
    res = run_cmd(["git", "status", "--porcelain", "--", "_posts/"], cwd=repo_root)
    if res.returncode != 0:
        return []
    posts: list[Path] = []
    for raw_line in res.stdout.splitlines():
        if len(raw_line) < 4:
            continue
        # Porcelain v1 format: XY <path> (or XY <old> -> <new>)
        rel_part = raw_line[3:].strip()
        if " -> " in rel_part:
            rel_part = rel_part.split(" -> ", 1)[1].strip()
        rel_part = rel_part.strip('"')
        candidate = repo_root / rel_part
        if candidate.is_file() and candidate.suffix == ".md":
            posts.append(candidate)
    return sorted(set(posts))


def check_git_sync(repo_root: Path, skip_remote: bool) -> list[str]:
    """Inspect local branch status and remote origin/master drift without mutating Git."""
    warnings: list[str] = []
    branch_res = run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo_root)
    branch = branch_res.stdout.strip() or "unknown"
    head_res = run_cmd(["git", "rev-parse", "HEAD"], cwd=repo_root)
    local_head = head_res.stdout.strip()

    print(f"[1/5] Git & Remote Sync (branch: {branch}, HEAD: {local_head[:8]})")

    ahead_behind = run_cmd(
        ["git", "rev-list", "--left-right", "--count", "HEAD...origin/master"],
        cwd=repo_root,
    )
    if ahead_behind.returncode == 0:
        parts = ahead_behind.stdout.strip().split()
        if len(parts) == 2:
            ahead, behind = int(parts[0]), int(parts[1])
            print(f"      Local vs cached origin/master: ahead={ahead}, behind={behind}")
            if behind > 0:
                warnings.append(
                    f"Cached origin/master is ahead by {behind} commit(s); run `git pull --ff-only` before pushing."
                )

    if not skip_remote:
        try:
            ls_res = run_cmd(
                ["git", "ls-remote", "--heads", "origin", "master"],
                cwd=repo_root,
                timeout=10,
            )
            if ls_res.returncode == 0 and ls_res.stdout.strip():
                remote_sha = ls_res.stdout.strip().split()[0]
                if remote_sha != local_head:
                    # Check if remote_sha is already an ancestor of HEAD
                    anc = run_cmd(
                        ["git", "merge-base", "--is-ancestor", remote_sha, "HEAD"],
                        cwd=repo_root,
                    )
                    if anc.returncode != 0:
                        warnings.append(
                            f"Remote origin/master ({remote_sha[:8]}) has commits not in HEAD "
                            "(likely `chore(translate)` delta); run `git pull --ff-only` before pushing."
                        )
                    else:
                        print(f"      Remote origin/master ({remote_sha[:8]}) is ancestor of HEAD.")
                else:
                    print(f"      Remote origin/master matches HEAD ({remote_sha[:8]}).")
            else:
                print("      Skipped live remote SHA comparison (unavailable or offline).")
        except subprocess.TimeoutExpired:
            print("      Skipped live remote SHA comparison (network timeout).")

    for w in warnings:
        print(f"      WARN: {w}")
    return warnings


def extract_cover_path(post_path: Path) -> str | None:
    """Extract image.path or cover frontmatter value from a Jekyll post."""
    lines = post_path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    in_image = False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if re.match(r"^image:\s*$", line):
            in_image = True
            continue
        if in_image:
            m = re.match(r"^\s+path:\s*(.+?)\s*$", line)
            if m:
                return m.group(1).strip().strip("\"'")
            if line and not line[0].isspace():
                in_image = False
        m_cover = re.match(r"^cover:\s*(.+?)\s*$", line)
        if m_cover:
            return m_cover.group(1).strip().strip("\"'")
    return None


def check_covers_and_lfs(repo_root: Path, posts: list[Path]) -> tuple[list[str], list[str]]:
    """Verify referenced cover images exist, follow LFS rules, and stay compact."""
    print("[2/5] Cover Images & Git LFS Rules")
    errors: list[str] = []
    warnings: list[str] = []

    gitattributes = repo_root / ".gitattributes"
    attr_text = gitattributes.read_text(encoding="utf-8") if gitattributes.is_file() else ""
    has_post_lfs_rule = "assets/img/post/** filter=lfs" in attr_text
    if not has_post_lfs_rule:
        warnings.append("Missing `assets/img/post/** filter=lfs` rule in .gitattributes.")

    lfs_res = run_cmd(["git", "lfs", "ls-files", "--name-only"], cwd=repo_root)
    lfs_files = set(lfs_res.stdout.splitlines()) if lfs_res.returncode == 0 else set()
    print(f"      Git LFS tracked objects: {len(lfs_files)} | post media rule active: {has_post_lfs_rule}")

    for post in posts:
        cover = extract_cover_path(post)
        if not cover:
            warnings.append(f"{post.name}: no `image.path` cover declared in frontmatter.")
            continue
        if cover.startswith(("http://", "https://")):
            continue
        rel_cover = cover.lstrip("/")
        cover_file = repo_root / rel_cover
        if not cover_file.is_file():
            errors.append(f"{post.name}: missing cover file `{rel_cover}`.")
            continue
        size = cover_file.stat().st_size
        if size > COVER_WARN_BYTES:
            warnings.append(
                f"{rel_cover} is {size / (1024 * 1024):.2f} MiB (> 2.0 MiB); compress to protect Git LFS bandwidth."
            )
        # If already committed in git, ensure it is tracked by LFS rather than raw git blob
        tracked_res = run_cmd(["git", "ls-files", "--error-unmatch", rel_cover], cwd=repo_root)
        if tracked_res.returncode == 0 and rel_cover not in lfs_files:
            errors.append(f"{rel_cover} is tracked in Git without LFS filter!")

    for w in warnings:
        print(f"      WARN: {w}")
    for e in errors:
        print(f"      FAIL: {e}")
    if not errors and not warnings:
        print(f"      OK: verified covers for {len(posts)} post(s).")
    return errors, warnings


def check_prepublish(repo_root: Path, posts: list[Path]) -> list[str]:
    """Run seo-content-optimizer prepublish_check.py on every target post."""
    print(f"[3/5] SEO & Structural Pre-publish Check ({len(posts)} post(s))")
    script = repo_root / ".agents/skills/seo-content-optimizer/scripts/prepublish_check.py"
    errors: list[str] = []
    if not script.is_file():
        return [f"Missing prepublish script: {script}"]

    for post in posts:
        rel_post = post.relative_to(repo_root)
        res = run_cmd([sys.executable, str(script), str(rel_post)], cwd=repo_root)
        if res.returncode != 0:
            detail = (res.stderr or res.stdout).strip().replace("\n", " | ")
            errors.append(f"{rel_post}: {detail}")
            print(f"      FAIL: {rel_post}")
        else:
            print(f"      PASS: {rel_post}")
    return errors


def check_static_assets(repo_root: Path, run_build: bool) -> tuple[list[str], list[str]]:
    """Optionally build _site and run tools/check-static-assets.py."""
    print("[4/5] Jekyll Build & Static Assets Check")
    errors: list[str] = []
    warnings: list[str] = []

    if run_build:
        print("      Running `JEKYLL_ENV=production bundle exec jekyll build --future`...")
        build_res = run_cmd(
            ["bundle", "exec", "jekyll", "build", "--future"],
            cwd=repo_root,
            timeout=180,
            extra_env={"JEKYLL_ENV": "production"},
        )
        if build_res.returncode != 0:
            errors.append(f"Jekyll build failed:\n{build_res.stderr or build_res.stdout}")
            return errors, warnings

    site_dir = repo_root / "_site"
    if not site_dir.is_dir():
        warnings.append(
            "_site/ does not exist yet; run `JEKYLL_ENV=production bundle exec jekyll build --future` (or pass --build)."
        )
        print(f"      WARN: {warnings[-1]}")
        return errors, warnings

    asset_script = repo_root / "tools/check-static-assets.py"
    res = run_cmd([sys.executable, str(asset_script), "_site"], cwd=repo_root)
    if res.returncode != 0:
        out = (res.stdout or res.stderr).strip()
        hint = ""
        if "External theme dependency" in out:
            hint = " (Hint: rebuild with `JEKYLL_ENV=production bundle exec jekyll build --future` or pass `--build`)"
        errors.append(f"check-static-assets.py failed{hint}:\n{out}")
        print("      FAIL: check-static-assets.py")
    else:
        print(f"      {res.stdout.strip()}")
    return errors, warnings


def print_wechat_dryrun_hints(repo_root: Path, posts: list[Path]) -> None:
    """Discover matching WeChat drafts and print safe read-only `--dry-run` commands."""
    print("[5/5] WeChat Draft Discovery & Read-Only `--dry-run` Hints")
    drafts_root = repo_root / "wechat-drafts"
    if not drafts_root.is_dir():
        print("      No wechat-drafts/ directory found.")
        return

    articles_dir = drafts_root / "articles"
    cards_dir = drafts_root / "cards"
    article_files = sorted(articles_dir.glob("*.md")) if articles_dir.is_dir() else []
    card_dirs = sorted(p for p in cards_dir.iterdir() if p.is_dir()) if cards_dir.is_dir() else []

    matched_commands: list[str] = []
    for post in posts:
        m = re.match(r"\d{4}-\d{2}-\d{2}-(.+)\.md$", post.name)
        if not m:
            continue
        slug = m.group(1)
        tokens = [
            t for t in slug.split("-")
            if len(t) >= 4 and t.lower() not in GENERIC_SLUG_TOKENS
        ]
        if not tokens:
            continue
        for af in article_files:
            if any(tok in af.stem.lower() for tok in tokens[:3]):
                cmd = f'wechat-pub sync "{af.relative_to(repo_root)}" --dry-run'
                if cmd not in matched_commands:
                    matched_commands.append(cmd)
        for cd in card_dirs:
            if any(tok in cd.name.lower() for tok in tokens[:3]):
                cmd = f'wechat-pub publish-dir "{cd.relative_to(repo_root)}" --dry-run'
                if cmd not in matched_commands:
                    matched_commands.append(cmd)

    if matched_commands:
        print("      Matched read-only preflight commands:")
        for cmd in matched_commands:
            print(f"        {cmd}")
    else:
        print(
            f"      No filename-matched drafts for current post selection "
            f"(available: {len(article_files)} articles, {len(card_dirs)} card dirs)."
        )
        print('      Batch card dry-run: wechat-pub publish-dir "wechat-drafts/cards" --all --dry-run')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("posts", nargs="*", help="Optional specific _posts/*.md files to check")
    parser.add_argument("--all", action="store_true", help="Check all posts under _posts/")
    parser.add_argument("--build", action="store_true", help="Run `bundle exec jekyll build --future` first")
    parser.add_argument("--skip-remote", action="store_true", help="Skip live `git ls-remote` check")
    args = parser.parse_args()

    repo_root = find_repo_root(Path(__file__).resolve().parent)

    if args.posts:
        target_posts = sorted((repo_root / p).resolve() if not Path(p).is_absolute() else Path(p) for p in args.posts)
    elif args.all:
        target_posts = sorted((repo_root / "_posts").glob("*.md"))
    else:
        target_posts = discover_changed_posts(repo_root)

    if not target_posts:
        print("No changed or untracked posts in _posts/; checking repository sync and static assets only.")

    warnings: list[str] = []
    errors: list[str] = []

    warnings.extend(check_git_sync(repo_root, skip_remote=args.skip_remote))

    if target_posts:
        cov_err, cov_warn = check_covers_and_lfs(repo_root, target_posts)
        errors.extend(cov_err)
        warnings.extend(cov_warn)
        errors.extend(check_prepublish(repo_root, target_posts))
    else:
        print("[2/5] Cover Images & Git LFS Rules (skipped: 0 target posts)")
        print("[3/5] SEO & Structural Pre-publish Check (skipped: 0 target posts)")

    asset_err, asset_warn = check_static_assets(repo_root, run_build=args.build)
    errors.extend(asset_err)
    warnings.extend(asset_warn)

    print_wechat_dryrun_hints(repo_root, target_posts)

    print("\n=== Ops Preflight Summary ===")
    print(f"Target posts: {len(target_posts)} | Warnings: {len(warnings)} | Errors: {len(errors)}")
    if errors:
        print("RESULT: FAIL")
        for err in errors:
            print(f"  - {err}")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
