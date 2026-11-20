# Optional Publication Evidence

Use the following record only when the user requests it or a reproducible
publication handoff needs machine-readable evidence. It is not a prerequisite
for every edit or publication review. The record captures a reviewer's declared
judgments, not certified truth, an identity system, or publication permission.

When used, bind it to the exact final post. Any post edit, including metadata or
punctuation, makes the prior binding stale. Read the current draft and reassess
the affected claims and editorial judgments before renewing the record; merely
changing the hash is not review. A record does not bind the built site: rebuild
the reviewed source for rendered checks.

## JSON Interface

All fields below are required. Both status fields accept `pass`, `blocked`, or
`not_reviewed`. Use `pass` only after review has completed with no unresolved
blocking issue. `material_review.unresolved` contains nonempty strings describing
remaining issues; it must be empty for the strict gate. For unresolved editorial
issues, use `editorial_review.status: blocked` and describe the gap in `summary`
and the relevant finding's `resolution`; do not claim it was fixed.

```json
{
  "schema_version": 1,
  "post_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "material_review": {
    "status": "not_reviewed",
    "summary": "Material review has not been performed.",
    "claims": [],
    "unresolved": []
  },
  "editorial_review": {
    "status": "not_reviewed",
    "summary": "Editorial review has not been performed.",
    "findings": []
  }
}
```

The zero hash is illustrative, not a usable record. Compute `post_sha256` from
the exact bytes of the final post as a 64-character SHA-256 hexadecimal string.
For example:

```bash
shasum -a 256 _posts/YYYY-MM-DD-example.md
```

`material_review.claims` is an array of objects with:

| Field | Required value |
| --- | --- |
| `quote` | Exact nonempty excerpt from the final post |
| `basis` | `documented`, `observed`, `inferred`, or `illustrative` |
| `evidence` | Nonempty source reference or observation and verification details |
| `scope` | Nonempty statement of applicable version, environment, or limits |

A source URL alone cannot substitute for checking its relevance. `inferred`
claims need their premises and limits; `illustrative` examples must be visibly
distinguished in the article and must not assert execution that did not happen.

`editorial_review.findings` is an array of objects with nonempty string fields
`original`, `problem`, and `resolution`. `original` preserves the pre-edit wording
or concrete passage description; unlike a claim's `quote`, it need not occur in
the final draft. `resolution` records the actual change and final reread result.

Empty `claims` or `findings` arrays are allowed when the review found no applicable
items, but the corresponding nonempty `summary` must explain that review took
place and why there were none. Empty arrays are not a shortcut around reading.

## Commands and Interpretation

For a publication structure check:

```bash
bundle exec jekyll build --future
python3 .agents/skills/seo-content-optimizer/scripts/prepublish_check.py _posts/YYYY-MM-DD-example.md
```

When optional recorded evidence is required:

```bash
python3 .agents/skills/seo-content-optimizer/scripts/prepublish_check.py _posts/YYYY-MM-DD-example.md --review /tmp/example-review.json --require-review
```

- Ordinary script mode reports `STRUCTURE: PASS` when deterministic checks pass
  and `CONTENT REVIEW: OUTSIDE_SCRIPT`. The latter describes the tool's scope;
  it neither means content passed nor means no human or AI reviewed it.
- `--review` checks the supplied record's schema, current post hash, and declared
  review statuses. It does not fetch sources, execute all examples, or judge prose.
- `--require-review` makes a current passing record mandatory for that explicit
  invocation. Missing or stale records, non-passing statuses, unresolved material
  issues, and deterministic structural errors fail with exit 1.
- Passing record validation establishes only structural checks and the declared
  current-source reviews. It does not independently prove facts, authorize
  publication, or demonstrate production delivery.
