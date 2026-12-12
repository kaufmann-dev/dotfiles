from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import prepare_corpus as pc  # noqa: E402


def _make_docx(path: Path, paragraphs: list[str], table_text: str | None = None) -> None:
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    body_parts = [f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>" for text in paragraphs]
    if table_text:
        body_parts.append(
            f"<w:tbl><w:tr><w:tc><w:p><w:r><w:t>{table_text}</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
        )
    xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:document xmlns:w="{ns}"><w:body>{"".join(body_parts)}</w:body></w:document>'
    )
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", xml)


def _prose(prefix: str, count: int = 180) -> str:
    sentences = []
    for idx in range(0, count, 12):
        words = [f"{prefix}w{n}" for n in range(idx, min(idx + 12, count))]
        sentences.append(" ".join(words) + ".")
    return "\n\n".join(" ".join(sentences[i : i + 3]) for i in range(0, len(sentences), 3))


class CleaningTests(unittest.TestCase):
    def test_strips_yaml_frontmatter_and_preserves_bare_double_dash(self) -> None:
        doc = (
            "---\n"
            "title: Field Notes\n"
            "date: 2026-01-10\n"
            "---\n\n"
            "First paragraph explains the system clearly.\n\n"
            "--\n\n"
            "Second paragraph after bare double dash must survive completely.\n"
        )
        blocks, _, _ = pc.clean_document(doc, ".md")
        joined = "\n".join(blocks)
        self.assertNotIn("Field Notes", joined)
        self.assertIn("First paragraph explains", joined)
        self.assertIn("Second paragraph after bare double dash must survive", joined)

    def test_rfc3676_signature_delimiter_truncates_signature_only(self) -> None:
        doc = (
            "Thanks for sending the updated schedule over today.\n\n"
            "-- \n"
            "Alex Example\n"
            "Senior Director of Things\n"
        )
        blocks, _, _ = pc.clean_document(doc, ".txt")
        joined = "\n".join(blocks)
        self.assertIn("Thanks for sending the updated schedule", joined)
        self.assertNotIn("Senior Director", joined)

    def test_preserves_short_structural_lines_and_strips_code_tables_quotes(self) -> None:
        doc = (
            "Hi team,\n\n"
            "> Quoted reply text should be ignored here.\n\n"
            "```python\nprint('ignored code block')\n```\n\n"
            "| Col A | Col B |\n| --- | --- |\n| 1 | 2 |\n\n"
            "See [the report](https://example.com/a:b) for concrete numbers and context.\n\n"
            "Best,\n"
        )
        blocks, short_lines, _ = pc.clean_document(doc, ".md")
        self.assertEqual(len(blocks), 1)
        self.assertIn("See the report for concrete numbers", blocks[0])
        self.assertNotIn("https://example.com", blocks[0])
        self.assertIn("Hi team,", short_lines)
        self.assertIn("Best,", short_lines)


class FormatExtractionTests(unittest.TestCase):
    def test_extracts_docx_and_html_and_skips_tables_and_scripts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docx_path = root / "note.docx"
            _make_docx(
                docx_path,
                ["First clear paragraph inside Word.", "Second paragraph with details."],
                table_text="Table cell must be skipped.",
            )
            html_path = root / "post.html"
            html_path.write_text(
                "<html><head><title>Ignored</title><script>var x = 1;</script></head>"
                "<body><p>Visible HTML prose here.</p>"
                "<blockquote>Quoted text skipped.</blockquote>"
                "<pre>code skipped</pre></body></html>",
                encoding="utf-8",
            )
            docx_text = pc.extract_file(docx_path, 1_000_000)
            self.assertIn("First clear paragraph", docx_text)
            self.assertNotIn("Table cell must be skipped", docx_text)

            html_text = pc.extract_file(html_path, 1_000_000)
            self.assertIn("Visible HTML prose here.", html_text)
            self.assertNotIn("var x = 1", html_text)
            self.assertNotIn("Quoted text skipped", html_text)
            self.assertNotIn("code skipped", html_text)


class StylometryTests(unittest.TestCase):
    def test_abbreviations_and_decimals_do_not_corrupt_sentence_lengths(self) -> None:
        doc = (
            "Dr. Smith tested v2.1 with e.g. 3.14 seconds latency on example.com today. "
            "In German, z.B. 12.5 ms works well too, and I'm not worried about it. "
            "But we shouldn't ignore real bottlenecks."
        )
        metrics = pc._document_metrics(doc)
        self.assertEqual(metrics["sentence_count"], 3.0)
        self.assertGreater(metrics["contractions_per_1000_words"], 0.0)
        self.assertGreater(metrics["first_person_singular_per_1000_words"], 0.0)
        self.assertGreater(metrics["first_person_plural_per_1000_words"], 0.0)
        self.assertGreater(metrics["conjunction_sentence_starters_share"], 0.3)
        self.assertGreater(metrics["mattr_50"], 0.5)


class PipelineAndLeakageTests(unittest.TestCase):
    def test_prepare_stratified_split_and_skips_binary_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp) / "corpus"
            (corpus / "emails").mkdir(parents=True)
            (corpus / "essays").mkdir(parents=True)

            # Near-duplicate family in emails
            dup = _prose("alpha", 170)
            (corpus / "emails" / "e1.txt").write_text(dup, encoding="utf-8")
            (corpus / "emails" / "e1-copy.txt").write_text(
                dup.rsplit(" ", 1)[0] + " revised.", encoding="utf-8"
            )
            (corpus / "emails" / "e2.txt").write_text(_prose("beta", 170), encoding="utf-8")
            (corpus / "emails" / "e3.txt").write_text(_prose("gamma", 170), encoding="utf-8")
            (corpus / "essays" / "s1.md").write_text(_prose("delta", 170), encoding="utf-8")
            (corpus / "essays" / "s2.md").write_text(_prose("epsilon", 170), encoding="utf-8")
            (corpus / "essays" / "broken.bin").write_bytes(b"\x00\x01binary")

            out_dir = Path(tmp) / "out"
            rc = pc.main(["prepare", str(corpus), "--out", str(out_dir)])
            self.assertEqual(rc, 0)

            summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["stats"]["document_families"], 5)
            self.assertEqual(summary["stats"]["holdout_mode"], "family")
            self.assertEqual(summary["stats"]["skipped_files"], 1)
            self.assertGreater(summary["stats"]["train_words"], 0)
            self.assertGreater(summary["stats"]["holdout_words"], 0)

            train_md = (out_dir / "train-corpus.md").read_text(encoding="utf-8")
            holdout_md = (out_dir / "holdout-corpus.md").read_text(encoding="utf-8")
            # Near-duplicate pair must stay together in the same split
            in_train = "emails/e1.txt" in train_md
            self.assertEqual(in_train, "emails/e1-copy.txt" in train_md)
            self.assertNotEqual(in_train, "emails/e1.txt" in holdout_md)

    def test_single_block_corpus_splits_into_nonempty_holdout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp) / "corpus"
            corpus.mkdir()
            # One paragraph, 650 words across 65 sentences -> splits cleanly
            one_block = " ".join(
                f"Sentence number {i} adds concrete detail for testing." for i in range(95)
            )
            (corpus / "single.txt").write_text(one_block, encoding="utf-8")
            out_dir = Path(tmp) / "out"
            rc = pc.main(["prepare", str(corpus), "--out", str(out_dir)])
            self.assertEqual(rc, 0)
            summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertGreater(summary["stats"]["holdout_words"], 0)

    def test_leakage_checker_flags_real_leaks_and_ignores_dates_and_tech_words(self) -> None:
        source = "The private quarterly forecast for alpha beta gamma delta epsilon zeta held."
        ngrams = set(pc._source_ngrams([source], size=8))

        clean_profile = (
            "# Voice profile\n\n"
            "- Write concisely about filesystem operations, API key rotation, and tool call errors.\n"
            "- Example calibration date: 2024-01-15 with budget range 100 - 20000.\n"
        )
        self.assertEqual(pc.check_leakage(clean_profile, ngrams), [])

        leaky_profile = (
            "# Voice profile\n\n"
            "- Reach out at person@example.com or +49 170 1234567.\n"
            "- Calibration: private quarterly forecast for alpha beta gamma delta epsilon.\n"
        )
        findings = pc.check_leakage(leaky_profile, ngrams)
        self.assertTrue(any("[email]" in f for f in findings))
        self.assertTrue(any("[phone]" in f for f in findings))
        self.assertTrue(any("[copied-phrase]" in f for f in findings))


if __name__ == "__main__":
    unittest.main()
