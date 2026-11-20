# SEO Pre-Publish Checklist

Use the publication checks relevant to the requested work. Ordinary polishing
needs direct editing and a semantic reread, not this full publication workflow.
Deterministic structure checks cannot establish facts or prose quality; a
checkbox records only the stated check.

## Structural and Rendered Checks

- [ ] Canonical post path is `_posts/YYYY-MM-DD-<slug>.md`; date and slug reflect
  the intended publication. Do not rename published posts without authorization.
- [ ] Required frontmatter is valid; metadata matches the article.
- [ ] Mermaid fences have `mermaid: true`; code fences have accurate languages;
  Liquid-conflicting examples are protected where needed.
- [ ] Body headings begin at H2 without skipped levels; rendered page has one H1.
- [ ] `bundle exec jekyll build --future` succeeds for the final source.
- [ ] `_site/posts/<slug>/index.html` has the intended canonical URL.
- [ ] Search index and sitemap include the intended URL.
- [ ] Relevant assets resolve; images have descriptive alt text.
- [ ] Pre-publish structural validation passes against the final build.

```bash
python3 .agents/skills/seo-content-optimizer/scripts/prepublish_check.py _posts/YYYY-MM-DD-example.md
```

Default mode reports `STRUCTURE: PASS` on success and
`CONTENT REVIEW: OUTSIDE_SCRIPT`. This is a tool boundary, not a content verdict
or evidence that no human or AI reviewed the draft.

## Semantic and Source Review

Use the [Semantic Editing Prompt](../../se-technical-writer/references/content-review.md#semantic-editing-prompt).
For publication, match source verification to the risk of consequential claims.

- [ ] Key claims remain within their actual evidence and applicable scope.
- [ ] Documentation, observation, inference, and illustration are distinguished;
  no invented experience, measurement, or execution result remains.
- [ ] Unsupported claims were removed or narrowed; essential missing material is
  listed separately and blocks readiness until resolved.
- [ ] Important reader problems were addressed and the final draft reread for
  content, organization, and expression, without filling a findings quota.
- [ ] Title, opening, description, headings, paragraphs, and visuals help the
  reader follow the reasoning without padding or unsupported promises.
- [ ] Links supply relevant sources or navigation; no link or keyword quota is used.

## Optional Recorded Evidence

Only when a reproducible handoff or user request needs JSON evidence, use the
[record contract](../../se-technical-writer/references/publication-evidence.md):

```bash
python3 .agents/skills/seo-content-optimizer/scripts/prepublish_check.py _posts/YYYY-MM-DD-example.md --review /tmp/example-review.json --require-review
```

The supplied record must describe review of the current draft, match its hash,
and declare passing reviews without unresolved material items. Review the current
version before renewing it; changing only the hash is insufficient. Validation
checks schema, binding, and declared statuses, not independent factual truth.
Absence of a record does not mean content was unreviewed.

## Delivery Status

State actual source/editorial review, build/structure results, unperformed checks,
and deployed observations separately. Local checks do not establish production
publication or authorization. Check Search Console or analytics only when requested.
