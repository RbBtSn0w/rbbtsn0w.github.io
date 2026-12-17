#!/usr/bin/env python3
"""Check structure independently of prose, plus optional release-review records."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / ".agents/skills/seo-content-optimizer/scripts/prepublish_check.py"
)


class PrepublishReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / "_config.yml").write_text("url: https://example.test\n")
        self.post = self.root / "_posts/2026-11-20-review-boundary.md"
        self.post.parent.mkdir()
        self.post.write_text(
            "---\n"
            'title: "Review boundary"\n'
            "date: 2026-11-20\n"
            "categories: [Engineering]\n"
            "tags: [review]\n"
            'description: "A synthetic article used to verify that structural checks '
            'and recorded content reviews remain separate."\n'
            "---\n\n"
            "## Scope\n\n"
            "This comparator is illustrative; equal keys need a defined policy.\n"
        )
        self.rendered = self.root / "_site/posts/review-boundary/index.html"
        self.rendered.parent.mkdir(parents=True)
        self.rendered.write_text(
            '<title>Review boundary</title><h1>Review boundary</h1>'
            '<meta name="description" content="Synthetic review fixture">'
            '<link rel="canonical" href="https://example.test/posts/review-boundary/">'
        )
        # These files model already-rendered output; this test does not run Jekyll.
        search = self.root / "_site/assets/js/data/search.json"
        search.parent.mkdir(parents=True)
        search.write_text('[{"url":"/posts/review-boundary/"}]')
        (self.root / "_site/sitemap.xml").write_text(
            "<urlset><url><loc>https://example.test/posts/review-boundary/</loc></url></urlset>"
        )
        self.review = self.root / "review.json"
        self.record = {
            "schema_version": 1,
            "post_sha256": hashlib.sha256(self.post.read_bytes()).hexdigest(),
            "material_review": {
                "status": "pass",
                "summary": "Checked the single illustrative claim against its stated scope.",
                "claims": [
                    {
                        "quote": "This comparator is illustrative",
                        "basis": "illustrative",
                        "evidence": "Synthetic case input: no production implementation was supplied.",
                        "scope": "Explains comparison behavior without asserting measured results.",
                    }
                ],
                "unresolved": [],
            },
            "editorial_review": {
                "status": "pass",
                "summary": "Checked the short draft for repetition and unsupported conclusions.",
                "findings": [
                    {
                        "original": "This production comparator guarantees a unique order.",
                        "problem": "Neither production identity nor unique keys were evidenced.",
                        "resolution": "Marked the example illustrative and retained the equal-key limit.",
                    }
                ],
            },
        }

    def run_check(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.post), *arguments],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def write_review(self) -> None:
        self.review.write_text(json.dumps(self.record))

    def reviewed_check(self) -> subprocess.CompletedProcess[str]:
        self.write_review()
        return self.run_check("--review", str(self.review), "--require-review")

    def assert_rejected(self, result: subprocess.CompletedProcess[str], reason: str) -> None:
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(reason, result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("LOCAL PRE-PUBLISH: PASS", result.stdout)

    def test_structure_success_does_not_claim_content_acceptance(self) -> None:
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("STRUCTURE: PASS", result.stdout)
        self.assertIn("CONTENT REVIEW: OUTSIDE_SCRIPT", result.stdout)
        self.assertNotIn("MATERIAL REVIEW:", result.stdout)
        self.assertNotIn("EDITORIAL REVIEW:", result.stdout)
        self.assertNotIn("--require-review", result.stdout)
        self.assertNotIn("--review", result.stdout)
        self.assertNotRegex(result.stdout, r"(?m)^PASS$")
        self.assertNotIn("LOCAL PRE-PUBLISH: PASS", result.stdout)

    def test_required_review_is_not_optional(self) -> None:
        self.assert_rejected(self.run_check("--require-review"), "review record is required")

    def test_accepted_reviews_are_bound_to_the_final_post(self) -> None:
        result = self.reviewed_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("MATERIAL REVIEW: PASS", result.stdout)
        self.assertIn("EDITORIAL REVIEW: PASS", result.stdout)
        self.assertIn("LOCAL PRE-PUBLISH: PASS", result.stdout)
        self.assertIn("does not independently verify", result.stdout)

    def test_editing_after_review_invalidates_the_record(self) -> None:
        self.write_review()
        with self.post.open("a") as handle:
            handle.write("\nAn extra conclusion added after review.\n")
        result = self.run_check("--review", str(self.review), "--require-review")
        self.assert_rejected(result, "does not match the current post")

    def test_an_unresolved_claim_cannot_be_marked_pass(self) -> None:
        self.record["material_review"]["unresolved"] = ["No logs support all tests passing."]
        self.assert_rejected(self.reviewed_check(), "unresolved")

    def test_blocked_and_unreviewed_verdicts_cannot_release(self) -> None:
        for section in ("material_review", "editorial_review"):
            for status in ("blocked", "not_reviewed"):
                with self.subTest(section=section, status=status):
                    self.record[section]["status"] = status
                    self.assert_rejected(self.reviewed_check(), section)
                    self.record[section]["status"] = "pass"

    def test_a_claim_needs_evidence_and_a_scope(self) -> None:
        for field in ("evidence", "scope"):
            with self.subTest(field=field):
                claim = self.record["material_review"]["claims"][0]
                original = claim[field]
                claim[field] = " "
                self.assert_rejected(self.reviewed_check(), field)
                claim[field] = original

    def test_a_claim_quote_must_belong_to_the_reviewed_post(self) -> None:
        self.record["material_review"]["claims"][0]["quote"] = "Unrelated article text"
        self.assert_rejected(self.reviewed_check(), "quote")

    def test_unknown_basis_is_rejected(self) -> None:
        self.record["material_review"]["claims"][0]["basis"] = "probably"
        self.assert_rejected(self.reviewed_check(), "basis")

    def test_review_summaries_and_findings_cannot_be_empty_placeholders(self) -> None:
        self.record["editorial_review"]["findings"][0]["resolution"] = ""
        self.assert_rejected(self.reviewed_check(), "resolution")
        self.record["editorial_review"]["findings"] = []
        self.record["editorial_review"]["summary"] = ""
        self.assert_rejected(self.reviewed_check(), "summary")

    def test_invalid_review_files_fail_without_a_traceback(self) -> None:
        for contents in (
            "{", "[]", "null", '{"schema_version": true}',
            '{"schema_version":' + "1" * 5000 + "}",
            "[" * 1200 + "0" + "]" * 1200,
        ):
            with self.subTest(contents=contents):
                self.review.write_text(contents)
                result = self.run_check("--review", str(self.review))
                self.assert_rejected(result, "review")

    def test_missing_review_file_is_reported(self) -> None:
        self.assert_rejected(self.run_check("--review", str(self.review)), "review")

    def test_a_review_record_does_not_override_structural_errors(self) -> None:
        self.rendered.write_text("<title>Review boundary</title>")
        result = self.reviewed_check()
        self.assert_rejected(result, "exactly one H1")
        self.assertIn("STRUCTURE: FAIL", result.stdout)

    def test_no_claims_or_findings_is_allowed_with_an_explanatory_review(self) -> None:
        self.record["material_review"]["claims"] = []
        self.record["material_review"]["summary"] = "Reviewed: no externally checkable claims remain."
        self.record["editorial_review"]["findings"] = []
        self.record["editorial_review"]["summary"] = "Reviewed: the accurate short passage needs no edits."
        result = self.reviewed_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_prose_style_does_not_change_structural_diagnostics(self) -> None:
        baseline = self.run_check()
        with self.post.open("a") as handle:
            handle.write(
                "\n不是设备方向，而是容器宽度决定布局。\n"
                "Quoted wording: 必经之路、范式跃迁、四大战役; notation: $4K$.\n"
                + "\n---\n" * 4
                + "术语（EnglishTerm）\n" * 9
            )
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, baseline.stdout)

    def test_body_heading_validation_remains_active(self) -> None:
        with self.post.open("a") as handle:
            handle.write("\n# A second page title\n")
        self.assert_rejected(self.run_check(), "body-level H1")

    def test_draft_markers_remain_a_structural_failure(self) -> None:
        with self.post.open("a") as handle:
            handle.write("\nTODO: provide the missing source.\n")
        self.assert_rejected(self.run_check(), "Draft markers")

    def test_broken_internal_links_remain_a_structural_failure(self) -> None:
        with self.post.open("a") as handle:
            handle.write("\n[Missing reference](/posts/missing-reference/)\n")
        self.assert_rejected(self.run_check(), "Internal post link")

    def test_internal_links_have_no_minimum_quota(self) -> None:
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("Fewer than 2 internal links", result.stdout)

    def test_combined_description_tag_is_not_reported_missing(self) -> None:
        original = self.rendered.read_text()
        for attributes in (
            'name="twitter:description" property="og:description"',
            'property="og:description" name="twitter:description"',
        ):
            with self.subTest(attributes=attributes):
                self.rendered.write_text(
                    original + f'<meta {attributes} content="Shared summary" />'
                )
                result = self.run_check()
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertNotIn("missing og:description", result.stdout)

    def test_combined_tag_preserves_both_names_and_decodes_content(self) -> None:
        parser_class = runpy.run_path(str(SCRIPT))["RenderedPageParser"]
        parser = parser_class()
        parser.feed(
            '<meta name="description" content="Search summary">'
            '<meta name="twitter:description" property="og:description" '
            'content="容器 &amp; &quot;屏幕&quot; &lt;布局&gt;" />'
        )
        self.assertEqual(parser.meta["description"], "Search summary")
        self.assertEqual(parser.meta.get("twitter:description"), '容器 & "屏幕" <布局>')
        self.assertEqual(parser.meta.get("og:description"), '容器 & "屏幕" <布局>')

    def test_twitter_summary_does_not_hide_missing_open_graph_summary(self) -> None:
        with self.rendered.open("a") as handle:
            handle.write('<meta name="twitter:description" content="Twitter only">')
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("missing og:description", result.stdout)

    def test_open_graph_summary_does_not_hide_missing_standard_summary(self) -> None:
        text = self.rendered.read_text().replace(
            '<meta name="description" content="Synthetic review fixture">',
            '<meta property="og:description" content="Open Graph only">',
        )
        self.rendered.write_text(text)
        self.assert_rejected(self.run_check(), "missing meta description")


if __name__ == "__main__":
    unittest.main()
