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

For Chinese engineering blog posts, target the editorial standard of top
Chinese technical publications such as **InfoQ China** engineering columns:
peer-to-peer, technically grounded, logically cohesive, and written directly in
native Chinese rather than translated from English documentation or padded with
defensive legal disclaimers. Do not anchor voice on local historical posts as
fixed templates; judge each article against native editorial clarity for its
subject and audience.

## Edit for Meaning Before Rhythm

Read the draft as a reader. Diagnose important passages before substantive
editing: quote the original, identify the reader problem, and explain the change.
Aim for 3–5 important findings when warranted; fewer is valid. Resolve missing or
unsupported substance before reorganizing it, then improve expression.

Keep accurate, natural sentences. Prefer familiar words, concrete verbs, and
clear relationships. Explain difficult ideas in manageable steps. Avoid forcing
every paragraph into the same length or sentence pattern. A paragraph should
develop a coherent idea; split it where the reader's task or subject changes.
State caveats and boundaries once where they materially change a decision,
rather than turning prose into a defensive specification sheet packed with
repeated modal qualifiers ("应 / 需要 / 不能 / 必须").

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
Address the stated audience; do not simplify a specialist article to a different
reader level by default.

### Native Chinese Technical Prose (InfoQ Editorial Standard)

Write Chinese technical articles from Chinese thought patterns instead of
translating English specifications sentence by sentence:

- **Use Chinese flow clauses (流水句), not stacked English pre-modifiers**:
  Avoid stuffing multiple conditions before `时` or `的` (bad: “使用 iOS 27 SDK
  或更高版本构建、仍将该键设为 `YES`，且未通过 X 指定忽略它时，系统会……” →
  good: “用 iOS 27 及以上 SDK 构建时，即便 `Info.plist` 里还留着
  `UIRequiresFullScreen = YES`，只要没显式配置提前忽略，系统在拖拽结束后依然会……” ).
- **Prefer concrete Chinese verbs over abstract English nominalizations**:
  Replace stiff translated noun phrases such as “处于前台且音频会话活跃的监听方”
  or “不直接等同于等比例的主观响度” with direct Chinese phrasing (“只有 App 处在前台、
  音频会话已激活时才会收到通知”；“播放器音量参数和人耳听到的响度并不是线性关系”).
- **Build logical progression instead of encyclopedia bullet-dumping**:
  Connect sentences through clear cause, contrast, and engineering rationale
  (why the old assumption breaks → how the mechanism works → what tradeoffs
  follow). Fold caveats naturally into the decision rather than appending a
  mechanical disclaimer after every paragraph (“具体取决于场景”“不代表……不等于……” ).
- **Keep a clear engineering viewpoint without fabricating experience**:
  Refusing to invent anecdotes does not require hiding behind vague, passive
  hedges. State concrete engineering recommendations and boundaries directly
  when the documented mechanism or supplied material supports them.
- **Keep prose and code cleanly separated**:
  In Chinese blog posts, keep code identifiers, API names, and necessary code
  comments in concise English, and move explanatory narrative out of code
  comments into the surrounding Chinese prose so the reader flows naturally
  between explanation and code.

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
For article covers (`cover.png`), prefer photorealistic editorial tabletop still
life (natural window light, real desk materials, authentic contact shadows)
optionally fused with real, recognizable digital-world artifacts (such as an
accurate Swift emblem or minimal unlabelled macOS window chrome) rather than
abstract AI neon, dark voids, or glassmorphism cards. Never synthesize
in-article screenshots, terminal evidence, or benchmark results. Label
illustrative material where readers might mistake it for an observation. Use
actual captures for before/after claims about product behavior.

Link to primary sources supporting specific claims and to related posts where
readers need prerequisite or deeper material. Use descriptive anchor text without
a link quota. Integrate source links naturally into sentences or group them in a
reference block rather than appending bare bracketed links after a Chinese period
(e.g., avoid `……。[文档名称](url)`), which reads like unedited citation markup and
renders awkwardly as trailing footnote anchors on WeChat. For series, provide
navigation where it helps readers reach relevant existing parts; do not insert
empty future links.

## Final Read

Check whether the promise, reasoning, evidence, and conclusion agree. Remove
redundancy and unsupported certainty; preserve necessary technical qualifications.
Keep review notes and requests for missing material outside the article. State
unresolved dependencies honestly and reread the final edited version. Ordinary
polishing needs no JSON record, hash, build, or publication handoff. Structural checks cannot perform that read on the editor's behalf.
