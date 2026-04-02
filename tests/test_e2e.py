from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from tex_parser.cli import main


class TestE2E(unittest.TestCase):
    def test_convert_zip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src_dir = tmp_path / "paper"
            src_dir.mkdir()
            (src_dir / "figures").mkdir()

            (src_dir / "main.tex").write_text(
                """
\\documentclass{article}
\\begin{document}
\\section{Introduction}
This is a test paragraph.

\\begin{equation}
E = mc^2
\\end{equation}

\\begin{figure}
\\includegraphics{figures/plot.png}
\\caption{A demo figure}
\\end{figure}
\\end{document}
""".strip(),
                encoding="utf-8",
            )
            (src_dir / "figures" / "plot.png").write_bytes(b"\x89PNG\r\n\x1a\n")

            archive = tmp_path / "paper.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                for file in src_dir.rglob("*"):
                    if file.is_file():
                        zf.write(file, arcname=file.relative_to(src_dir))

            out_dir = tmp_path / "out"
            code = main([str(archive), "-o", str(out_dir)])
            self.assertEqual(code, 0)

            json_path = out_dir / "output.json"
            md_path = out_dir / "output.md"
            self.assertTrue(json_path.exists())
            self.assertTrue(md_path.exists())

            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertIn("blocks", payload)
            self.assertIn("warnings", payload)
            self.assertGreater(len(payload["blocks"]), 0)

            md = md_path.read_text(encoding="utf-8")
            self.assertIn("Introduction", md)
            self.assertIn("![A demo figure]", md)


if __name__ == "__main__":
    unittest.main()
