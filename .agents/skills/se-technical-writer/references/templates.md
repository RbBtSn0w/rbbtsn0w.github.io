# Technical Writing Templates

Use these as optional organizational sketches. Keep only sections that serve the
reader's task; no template requires a TL;DR, summary, personal story, fixed number
of sections, paragraph sentences, or links. Template prompts are authoring aids:
replace or remove them in the actual draft, and keep missing-material requests
outside the article. Templates do not require JSON review records, hashes,
builds, or publication handoffs for ordinary editing.

For Jekyll/Chirpy, frontmatter supplies the H1. Other document formats may use a
body title. Do not copy a document H1 into a Jekyll post body.

## Technical Blog Post

```markdown
---
layout: post
title: "[Specific title supported by the content]"
date: YYYY-MM-DD HH:MM:SS +0800
categories: [Engineering, Apple]
tags: [topic, relevant-term]
description: "[Accurate description of the article's question and useful result.]"
---

[Establish the question, supported observation, or conclusion.]

## [Context or Method]
[Explain the constraints and how the claim was investigated.]

## [Mechanism or Explanation]
[Develop the reasoning with relevant sources or examples.]

## [Implementation or Decision]
[Explain the design and relevant tradeoffs.]

## [Verification and Scope]
[Describe actual evidence, its limits, and implications for the reader.]
```

Add `mermaid: true` to frontmatter if Mermaid fences are used. Describe author
experience only when actual material supports it. A sourced explanation may use
a different structure without a debugging narrative or implementation section.

## Series Article

Start from the blog sketch and make this installment's question clear. Explain
prior context only as needed to understand it. Link to existing related parts at
useful navigation points; do not require duplicate navigation or an invented next
installment. A recap, preview, or summary is optional.

## Troubleshooting Guide

Organize around **symptom → diagnosis → resolution → verification** when the
material supports a known cause. Include exact errors and affected environments.
If the cause remains a hypothesis, label it as such and explain how to distinguish
it from alternatives. Give fix commands and expected behavior without implying
that commands were executed when they were not.

## Feature or API Documentation

Use an overview, working entry example, core concepts, API details, and
troubleshooting as appropriate. Explain parameters, return values, errors, and
integration constraints where needed. Avoid an empty section for each heading.

## Step-by-Step Tutorial

State the result and prerequisites, then sequence actions by dependency. Explain
why each meaningful step matters and how readers can verify progress. Use actual
code and observed results for claims about a tested environment; mark conceptual
examples and unexecuted expectations clearly. Further exercises are optional.

## Architecture Decision Record

```markdown
# ADR-[Number]: [Decision]

**Status**: [Proposed | Accepted | Deprecated | Superseded]
**Date**: YYYY-MM-DD

## Context
[Constraints, evidence, and forces behind the decision.]

## Decision
[The chosen change and its scope.]

## Consequences
[Benefits, costs, and remaining risks.]

## Alternatives Considered
[Relevant alternatives and why they were not selected.]

## References
[Evidence that informed the decision.]
```

Keep each ADR focused on a decision. Preserve accepted decision history; use a
superseding record when later context changes it. Do not fabricate metrics or
people's approval to fill fields.

## User Guide

Organize by tasks users need to complete. Include prerequisites, actions, expected
results, and recovery advice where needed. Use actual screenshots for UI steps.
State usability-test results only if tests took place; do not claim testing as a
property of the template. Add FAQs or additional resources when they answer
questions the main workflow leaves open.
