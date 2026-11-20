---
name: seo-content-optimizer
description: Use when preparing a technical blog post or developer documentation page for Jekyll/Chirpy publication, search visibility, rendered HTML quality, internal linking, and post-publish feedback.
---

# SEO Content Optimizer

Own metadata, discoverability, links, and rendered-page checks. Preserve technical
substance, factual scope, code, and the author's expression. Use
[SE Technical Writer](../se-technical-writer/SKILL.md) or equivalent semantic review
when technical or editorial questions need attention. A structural pass cannot
establish factual accuracy or prose quality.

## Inputs and Outputs

Establish the draft path, intended URL and date, audience, language, and search
intent from context. Deliver the requested metadata or linking changes and a
proportionate explanation of important findings. Ordinary edits do not require
JSON, hashing, a build, or a publication handoff. Do not generate artifact quotas.

## Boundaries

- Preserve code blocks, technical meaning, factual scope, and natural sentences.
  Do not add anecdotes, benchmarks, causal claims, sections, keywords, or internal
  links to fill targets or manufacture a stronger promise.
- Return proposed technical changes to the writer or reviewer as needed rather
  than silently changing API guidance or examples. Factual metadata needs the
  same support as the body.
- Use semantic judgment for wording. Scripts check deterministic structure; do
  not use phrase matching to classify prose quality.
- A passing command is not publication permission. Preserve repository
  authorization boundaries for posts, media, configuration, dependencies, and deployment.

## Workflow

### 1. Read the Actual Draft

Read the draft to understand its audience, question, supported conclusion, and
existing review context. Apply the shared
[Semantic Editing Prompt](../se-technical-writer/references/content-review.md#semantic-editing-prompt)
when editorial changes are needed. Do not infer review happened from polished
appearance, or infer it did not happen from an absent JSON record.

Identify metadata, heading, path, image, and rendered-page defects within scope.
The [SEO Checklist](references/seo-checklist.md) separates deterministic checks
from semantic review. Optional summaries, illustrations, and related links are
not publication defects by their absence.

### 2. Improve Discoverability Without Padding

Use the audience's vocabulary naturally where it clarifies the title,
description, headings, or explanation. Follow
[Frontmatter Specification](references/frontmatter-spec.md) for field and path
conventions. Titles and descriptions must reflect supported content. Keep
paragraphs coherent by meaning rather than sentence counts.

Use [Linking Strategy](references/linking-strategy.md) for useful sources and
navigation. Add no links solely to meet a minimum. Do not require a TL;DR,
closing recap, call to action, or keywords in a fixed number of headings.
Reread changed passages for meaning and return consequential factual or code
changes for technical review.

### 3. Validate Publication Work, When Requested

For formal publication, resolve relevant source and editorial questions with
verification matched to risk. Keep missing-material requests and review notes
outside the canonical article. Build and check the final source:

```bash
bundle exec jekyll build --future
python3 .agents/skills/seo-content-optimizer/scripts/prepublish_check.py _posts/YYYY-MM-DD-example.md
```

Ordinary script mode reports `STRUCTURE: PASS` on deterministic success and
`CONTENT REVIEW: OUTSIDE_SCRIPT`. This does not establish prose or factual
quality, and it does not say whether a reviewer read the content.

Verify the expected `_site/posts/<slug>/index.html`, H1, canonical URL, search
index and sitemap entries, and relevant assets. The script does not replace
source reading, example execution, external URL verification, or visual
inspection; state which checks were actually performed.

Use optional JSON evidence only for an explicitly needed reproducible handoff
or user request. The shared [Publication Evidence](../se-technical-writer/references/publication-evidence.md)
defines its schema and `--review` / `--require-review` interfaces. If used, bind
renewed review judgments to the current draft after changes; do not update only
the hash. Record validation checks declarations and binding, not their factual truth.

### 4. Complete the Requested Work

Report material limitations and actual checks in proportion to scope. For
publication, distinguish source/editorial review, build/structure, and deployed
observations. Local readiness does not establish production delivery. Use actual
search or analytics observations for requested follow-up; do not infer ranking
improvement from metadata edits.
