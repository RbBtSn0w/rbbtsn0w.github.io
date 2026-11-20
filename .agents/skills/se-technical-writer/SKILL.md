---
name: se-technical-writer
description: Use when writing or revising technical blogs, developer documentation, tutorials, troubleshooting guides, ADRs, or educational content where technical accuracy, structure, and reader experience matter.
---

# SE Technical Writer

Own technical substance, evidence, organization, and expression. For ordinary
polishing, edit the draft directly and briefly explain important changes when
useful. Do not turn a copy edit into a publishing workflow: no JSON record,
hash, build, or SEO handoff is required unless that work is requested.

## Inputs and Deliverables

Establish the audience, reader outcome, content type, source material, and draft
path from context. Ask only when missing information changes the task. Follow
the article's language and preserve the author's technical detail and judgments.

Deliver the requested draft or revision. Keep missing-evidence requests and
review commentary outside the article. Preserve natural, accurate sentences;
do not rewrite them merely to impose a uniform tone.

## Workflow

### 1. Read and Edit for Meaning

Read and apply the [Semantic Editing Prompt](references/content-review.md#semantic-editing-prompt)
when writing or revising prose. Read the whole draft, then address
**content → organization → expression**. For substantive revisions, identify the
3–5 passages that most affect understanding, with original wording, the reader
problem, and the proposed change. Use fewer when appropriate; light polishing
needs no long audit.

Delete empty claims and repetition, clarify relationships, and keep conclusions
within the supplied material. Do not invent debugging incidents, measurements,
quotes, decisions, habitual phrases, emotions, or first-person experience. List
unsupported essentials separately for the author rather than filling the gap.
For Chinese posts, write in idiomatic Chinese technical-publication prose (on
par with InfoQ China engineering columns): break up English-style nested
clauses and nominalized translationese into natural Chinese sentence flow
without sacrificing technical precision. Use the
[Style Guide](references/style-guide.md) in context and
[Templates](references/templates.md) only when they help organize the material.
Do not impose forbidden-word lists or sentence, paragraph, heading, or link quotas.

### 2. Preserve Technical Integrity

Distinguish documented behavior, observed results, inference, and illustration.
An edit must not broaden a local observation into a benchmark or turn source
material into an account of the author's testing. Preserve necessary caveats,
API names, code, and compatibility boundaries. For uncertain consequential claims,
consult relevant sources or narrow the wording; do not silently certify them.

Keep snippets syntactically valid and use real APIs. Label conceptual examples
as illustrative and explain relevant omissions. Describe commands, output, and
examples as tested only when actually executed. Do not fabricate logs or output.

### 3. Reread the Revision

Compare the final draft with its intended meaning. Check factual scope, missing
reasoning, transitions, repetition, overstated conclusions, and (for Chinese
articles) whether any passage still reads like translated English documentation
or a rigid compliance checklist. Confirm important edits helped the reader
without introducing unsupported material or erasing the author's judgment. Stop
when the requested edit is complete.

## Publication Work, When Requested

For formal publication, verify consequential claims through **claim → source →
scope**, with effort matched to risk. Check numbers, platform versions, causal
explanations, compatibility, experiences, and runnable examples against primary
documentation, relevant code, or actual observations. Check source relevance,
applicable environment, and currency; a URL alone does not support a claim.
Report actual verification and unperformed checks. Remove or narrow unsupported
claims; essential unresolved material blocks publication readiness.

Hand the final Jekyll draft to [SEO Content Optimizer](../seo-content-optimizer/SKILL.md)
for metadata and rendered-page checks as needed. Run the repository's build and
pre-publish checks for the publication gate. Structural success cannot establish
factual accuracy or prose quality, and it does not authorize publication.

Use the optional JSON record in [Publication Evidence](references/publication-evidence.md)
only when a reproducible handoff or the user requires it. Ordinary editing and
publication review do not inherently require a record or hash. If a record is
used, it must describe review of the current draft; changing only the hash does
not renew an old review.

## Jekyll and Example Integrity

- The canonical post lives at `_posts/YYYY-MM-DD-<slug>.md`.
- Frontmatter renders the H1; start body sections at H2 without skipped levels.
- Set `mermaid: true` when the body contains Mermaid code fences.
- Give fences accurate language identifiers. Wrap Liquid-conflicting examples
  in `{% raw %}...{% endraw %}` where required by Jekyll.
- Keep ordinary numbers and resolutions out of math delimiters; reserve math
  rendering for mathematical expressions.
- Use real captures and actual output for claimed observations. Generated
  illustrations cannot establish product behavior.
- Leave no unresolved placeholders or fabricated output in a finished draft.

## Completion

Report important changes and limitations in proportion to the work. For
publication, distinguish source review, executed examples, build/structure checks,
and deployed-site observations. Stop after authorized local work; publishing is
a separate authorization.
