# Technical Writing Style Guide

## Evidence and Voice

Write from what the material supports. An author record can support personal
experience; official documentation supports documented behavior; observed results
support the environment actually tested. None is interchangeable. Preserve real
experience without imposing an anecdote count or inventing an engineering story.
Use the [Semantic Editing Prompt](content-review.md#semantic-editing-prompt)
for the editorial read; publication evidence is optional and task-dependent.

Prefer concrete symptoms, decisions, and consequences to claims of importance.
Evaluate wording by its meaning in the passage, not by a blacklist of phrases.
A metaphor may clarify an unfamiliar mechanism; remove it when it exaggerates
what happened or replaces an explanation. Do not manufacture a more human voice
by adding emotion, first-person pronouns, failure stories, or uncertainty.

Useful repository examples, when relevant to the task:

- `_posts/2026-09-18-xcode27-mcpbridge-architecture.md`: a concrete question,
  inspection method, and distinction between observation and inference.
- `_posts/2026-03-26-speckit-extension-architecture-refactoring.md`: an actual
  debugging and review loop with explicit tradeoffs.

These illustrate decisions rather than a voice to copy or evidence for a new post.

## Edit for Meaning Before Rhythm

Read the draft as a reader. Diagnose important passages before substantive
editing: quote the original, identify the reader problem, and explain the change.
Aim for 3–5 important findings when warranted; fewer is valid. Resolve missing or
unsupported substance before reorganizing it, then improve expression.

Keep accurate, natural sentences. Prefer familiar words, concrete verbs, and
clear relationships. Explain difficult ideas in manageable steps. Avoid forcing
every paragraph into the same length or sentence pattern. A paragraph should
develop a coherent idea; split it where the reader's task or subject changes.

Do not force an opening hook, TL;DR, takeaway after every section, closing summary,
call to action, or symmetrical section count. Use each only when it helps the
reader. Headings and transitions should show the reasoning; visual separators
are useful only at a real structural break.

## Terminology and Language

Use the same term for the same concept. Maintain a terminology note for long
articles or series when it prevents ambiguity, rather than as a routine artifact.
Explain unfamiliar abbreviations on first use. Keep familiar API, SDK, MCP, Git,
and product names in their established form; avoid repeated translations of
ordinary phrases.

For Chinese posts, use Chinese punctuation in prose and spaces between Chinese
characters and English words or numbers. Follow the existing article's language.
Use English punctuation and identifiers in code. Address the stated audience;
do not simplify a specialist article to a different reader level by default.

## Technical Examples

- Include an accurate language identifier on every fence.
- State versions and environment when they affect reproducibility or scope.
- Show observed output only when actually captured. Distinguish expected behavior
  from observed results; do not invent sample logs as evidence.
- Mark illustrative code and explain relevant omissions. Keep syntax and APIs
  valid; do not present it as production-tested code.
- Explain performance implications only when relevant and supported. For numbers,
  identify the measurement method, comparison baseline, and environment.
- In Jekyll posts, use frontmatter for the title and body sections at H2 or below.
  Enable `mermaid: true` for Mermaid fences and protect Liquid-conflicting code.
- Use math rendering for equations, not ordinary percentages, ratios, or `4K`.

## Visuals and Links

Choose a visual for the explanation it saves: Mermaid for topology or sequence,
a table for comparison, and screenshots for real UI states. Avoid adding a diagram
that restates nearby prose without clarifying relationships.

Give images descriptive alt text; explain complex diagrams with captions that
identify what the reader should notice. Keep media in
`/assets/img/post/<post-slug>/` and follow the repository's Git LFS rules. Use
readable dimensions and formats suited to the content, particularly for UI text.

Generate an illustration only when a visual helps and actual evidence is not
being claimed. Prefer a restrained visual style appropriate to the article.
Never synthesize screenshots, terminal evidence, benchmark results, or official
brand assets. Label illustrative material where readers might mistake it for an
observation. Use actual captures for before/after claims about product behavior.

Link to primary sources supporting specific claims and to related posts where
readers need prerequisite or deeper material. Use descriptive anchor text without
a link quota. For series, provide navigation where it helps readers reach relevant
existing parts; do not insert empty future links.

## Final Read

Check whether the promise, reasoning, evidence, and conclusion agree. Remove
redundancy and unsupported certainty; preserve necessary technical qualifications.
Keep review notes and requests for missing material outside the article. State
unresolved dependencies honestly and reread the final edited version. Ordinary
polishing needs no JSON record, hash, build, or publication handoff. Structural checks cannot perform that read on the editor's behalf.
