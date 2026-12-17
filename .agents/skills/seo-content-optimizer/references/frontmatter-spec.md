# Jekyll/Chirpy Frontmatter Specification

This document defines the SEO-optimized Frontmatter conventions for the blog at [rbbtsn0w.me](https://rbbtsn0w.me), built with `jekyll-theme-chirpy`.

---

## Required Fields

### `layout`
- **Value**: `post` (for blog posts)
- **Note**: Inherited from `_config.yml` defaults — usually no need to set explicitly.

### `title`
- **SEO Rules**:
  - **Length**: Aim for concise titles that remain useful when truncated in search results
  - **Primary query/topic**: Should appear in the title when natural, ideally near the beginning
  - **Compelling**: Describe the supported result or question clearly; avoid exaggerated promises
  - **Accuracy**: Must describe the actual page content without overpromising
- **Examples**:
  - ✅ `"MCP Apps 实战：三步为工具添加交互式 UI"` (keyword upfront, value promise)
  - ❌ `"我最近试了一些新东西关于 MCP"` (vague, keyword buried)

### `date`
- **Format**: `YYYY-MM-DD` or `YYYY-MM-DD HH:MM:SS +TIMEZONE`
- **Example**: `2026-01-27 16:40:00 +0800`

### `categories`
- **Rules**:
  - Choose only categories that meaningfully organize the post
  - Choose from the established site taxonomy to maintain consistency
  - Categories are used in URL generation (`/categories/:name/`)
- **Current site categories** (maintain this list):
  - `AI`, `Project`, `Xcode`, `iOS`, `Life`, `Web`, `Tools`
- **Example**: `[AI, Project]`

### `tags`
- **Rules**:
  - Use relevant tags without filling a numeric quota
  - Include topic terms that readers actually use when they identify the content
  - Use lowercase, hyphenated format for multi-word tags
  - Tags are used in archive pages (`/tags/:name/`)
- **Example**: `[mcp, mcp-apps, agentic-ui, javascript]`

### `description`
- **SEO Rules**:
  - **Length**: Aim for one or two concise sentences; keep within **80–120 characters** when the post will also be synced to WeChat Official Account (`wechat-publisher` maps `description` to WeChat `digest`, which has a hard 128-character limit). For blog-only posts, 120–160 characters remains a useful working range, not a hard ranking rule
  - **Primary query/topic**: Must appear naturally in the description when it helps clarify the page
  - **Value promise**: Tell the reader exactly what they'll learn or gain
  - **Action-oriented**: Use verbs like "learn", "discover", "build", "solve"
- **Examples**:
  - ✅ `"Model Context Protocol (MCP) 迎来首个官方扩展：MCP Apps。本文将带你了解如何通过简单的步骤，为你现有的 MCP 工具添加交互式 UI。"` (154 chars, keyword present, clear promise)
  - ❌ `"这篇文章讲了一些关于 MCP 的内容。"` (vague, no value promise)

---

## Recommended Fields

### `image`
- **Purpose**: Cover image for social sharing (Open Graph) and in-post visual
- **Format**:
  ```yaml
  image:
    path: /assets/img/post/<slug>/cover.png
    alt: "Descriptive text including relevant keyword"
  ```
- **Note**: Even if not set, `jekyll-seo-tag` will fallback to site defaults. Set it when an appropriate image improves the sharing presentation; do not infer a CTR change without measurements.

### `pin`
- **Value**: `true` to pin the post to the home page
- **Use**: Only for evergreen, high-traffic content

### `math` / `mermaid`
- **Value**: `true` to enable MathJax or Mermaid rendering
- **Note**: Only set when the post actually uses these features
- **Mermaid gate**: If the Markdown body contains a `mermaid` code fence, frontmatter MUST include `mermaid: true`. Without it, Chirpy will not load Mermaid rendering for the post.

---

## Permalink / Slug Strategy

The site uses the permalink pattern: `/posts/:title/` (configured in `_config.yml`).

- **Slug** is derived from the filename: `YYYY-MM-DD-<slug>.md`
- **Rules**:
  - Keep the slug **short and keyword-rich**: `/posts/mcp-apps-guide/` not `/posts/my-article-about-mcp-apps-and-how-to-use-them/`
  - Use **hyphens** as separators (not underscores)
  - **Avoid dates** in the slug (the date is already in the filename)
  - **Avoid stop words** (a, the, and, or, is, in, to) unless they're part of a keyword phrase
- **Examples**:
  - ✅ `2026-01-27-mcp-apps-guide.md` → `/posts/mcp-apps-guide/`
  - ❌ `2026-01-27-my-article-about-how-to-create-mcp-apps-in-2026.md`

### Publishability Gate

For blog posts, the filesystem path is part of the publishing contract:

- **Required path**: `_posts/YYYY-MM-DD-<slug>.md`
- **Expected URL**: `/posts/<slug>/`
- **Date consistency**: The filename date and frontmatter `date` should represent the intended publish date.
- **Failure mode**: A Markdown file inside `_posts/` without the `YYYY-MM-DD-` prefix is not collected as a Jekyll post. GitHub Pages can still build and deploy successfully, but the article URL will be missing.
- **Rendered verification**: After `jekyll build`, confirm `_site/posts/<slug>/index.html`, `_site/assets/js/data/search.json`, and `_site/sitemap.xml` include the expected URL.

---

## Complete Example

```yaml
---
layout: post
title: "从文本到交互：如何将你的 MCP Server 升级为 MCP App"
date: 2026-01-27 16:40:00 +0800
categories: [AI, Project]
tags: [mcp, mcp-apps, agentic-ui, javascript]
description: "MCP 迎来首个官方扩展：MCP Apps。本文带你通过三步，为现有 MCP 工具添加交互式 UI。"
image:
  path: /assets/img/post/mcp-apps-guide/cover.png
  alt: "MCP Apps architecture showing tool-to-UI flow"
---
```

---

## Anti-Patterns

| Problem | Why it hurts SEO | Fix |
|---------|-----------------|-----|
| Title obscures the topic | Readers cannot identify the page's relevance | Make the supported subject and result clear; length is advisory |
| No `description` | Google auto-generates one (often poorly) | Always write a manual description |
| Body starts with `# Title` | Can create duplicate H1 on rendered Jekyll posts | Put the title in frontmatter; open with useful prose or an appropriate H2 |
| Mermaid diagram without `mermaid: true` | Diagram source may render as raw code instead of an interactive diagram | Add `mermaid: true` to frontmatter when using ` ```mermaid` |
| Generic tags like `tech`, `blog` | Too broad, no search value | Use specific, searchable terms |
| Same categories on every post | Dilutes category archive value | Use categories that genuinely group content |
| Missing or unsuitable sharing image | Sharing presentation may lack useful context | Use an appropriate image when it helps; avoid decorative filler |

## Review Boundary

Field validity and rendered metadata do not verify technical claims or editorial
quality. Reread metadata changes for meaning; do not add unsupported version
claims or promises. Ordinary metadata edits need no JSON or hashing. If optional
recorded evidence is used, edits require reassessment and a renewed current-draft
binding under [Publication Evidence](../../se-technical-writer/references/publication-evidence.md).
Updating only the hash does not renew a review.
