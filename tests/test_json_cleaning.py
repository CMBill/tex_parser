from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tex_parser.bibliography import _clean_bbl_text
from tex_parser.json_writer import write_json
from tex_parser.models import Block, ParseResult, SourceSpan


class TestJsonCleaning(unittest.TestCase):
    def test_write_json_cleans_text_and_strips_duplicate_meta(self) -> None:
        block = Block(
            id="b00001",
            type="paragraph",
            text="Intro \\cite{Key} with \\textbf{bold} and \\vspace{1cm}",
            raw_text="Intro \\cite{Key} with \\textbf{bold} and \\vspace{1cm}",
            citations=["Key"],
            source_span=SourceSpan(file="merged.tex", start_line=1, end_line=1),
        )
        result = ParseResult(
            blocks=[block],
            warnings=[],
            assets=[],
            metadata={
                "input_archive": "sample.zip",
                "main_tex": "main.tex",
                "source_files": ["main.tex"],
                "bibliography_source": None,
                "bibliography": {"Key": "Author. Title."},
                "citation_order": ["Key"],
                "citation_index": {"Key": 1},
                "references": [{"number": 1, "key": "Key", "text": "Author. Title."}],
                "generated_at": "2026-04-02T00:00:00+00:00",
                "title": "Sample",
                "format_version": "1.0",
            },
        )

        with tempfile.TemporaryDirectory() as tmp:
            output_path = Path(tmp) / "output.json"
            write_json(result, output_path)
            payload = json.loads(output_path.read_text(encoding="utf-8"))

        self.assertNotIn("bibliography", payload["doc_meta"])
        self.assertNotIn("citation_index", payload["doc_meta"])
        self.assertNotIn("citation_order", payload["doc_meta"])
        self.assertEqual(payload["references"][0]["key"], "Key")
        self.assertEqual(payload["blocks"][0]["text"], "Intro [1] with bold and")
        self.assertEqual(payload["blocks"][0]["raw_text"], "Intro \\cite{Key} with \\textbf{bold} and \\vspace{1cm}")
        self.assertNotIn("\\cite", payload["blocks"][0]["text"])

    def test_clean_bbl_text_removes_bibliography_wrapper(self) -> None:
        cleaned = _clean_bbl_text("Author. Title. \\endthebibliography")
        self.assertNotIn("\\endthebibliography", cleaned)
        self.assertTrue(cleaned.endswith("."))


if __name__ == "__main__":
    unittest.main()
