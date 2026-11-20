# Content Review

## Semantic Editing Prompt

Use this prompt directly for prose editing, adapting only to the requested scope:

> Read the whole draft before changing it. Work in this order: content,
> organization, then expression. Identify the 3–5 passages that most affect
> understanding, if that many exist: quote the original wording or identify the
> passage, explain its concrete reader problem, and propose the change. Do not
> invent findings to fill a quota; light polishing needs no long audit.
>
> Edit the draft directly. Remove empty statements and repetition, make the
> reasoning and transitions clear, and keep conclusions within what the material
> supports. Put essential missing evidence or context in a separate note; do not
> invent experiences, measurements, habitual phrases, emotions, or certainty.
> Preserve technical detail, necessary qualifications, the author's judgments,
> and natural, accurate sentences. For Chinese articles, write in native
> Chinese engineering-column prose (like InfoQ China technical deep dives):
> replace English-to-Chinese translationese, stacked pre-modifiers, abstract
> nominalizations, and defensive spec-sheet clauses with natural Chinese
> flow and clear cause-and-effect transitions. Do not rewrite merely to
> standardize tone.
>
> Reread the revision for meaning: did the edits resolve the reader problems,
> preserve the intended claims, read naturally to a native speaker in the
> article's language, and avoid introducing any unsupported implication?
> Judge language in context, without forbidden words, sentence-pattern rules,
> paragraph-length targets, or link quotas. Return the revised draft and only
> the short explanation or missing-material note useful for this task.

Ordinary polishing does not require JSON, hashing, a site build, or a publication
handoff. A semantic read is the review; absence of a machine-readable record says
nothing about whether an author or agent performed it.

## Publication Review

When publication is requested, check consequential claims through **claim →
source → scope**. Match verification effort to the risk of numbers, versions,
causal explanations, compatibility, personal experience, and code claims. Use
primary sources or actual observations, check that they support the wording,
and distinguish documentation, observation, inference, and illustration. Remove
or narrow unsupported claims; list missing material separately. Do not invent
support to complete the draft.

Run the repository's publication build and structural checks for the final source
when claiming that gate. They do not assess prose meaning or independently prove
facts. Report what was read, checked, executed, and left unverified.

Read [Optional Publication Evidence](publication-evidence.md) only when the user
requests recorded evidence or a reproducible handoff explicitly needs it.
