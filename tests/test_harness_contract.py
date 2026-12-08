"""Repository-level tests for the initial Harness contract."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HarnessContractTests(unittest.TestCase):
    def test_required_context_files_exist(self) -> None:
        for relative in (
            "AGENTS.md", "ARCHITECTURE.md", "docs/README.md", "docs/PRODUCT.md",
            "docs/SECURITY.md", "docs/QUALITY_SCORE.md", "docs/PLANS.md",
        ):
            with self.subTest(path=relative):
                self.assertTrue((ROOT / relative).is_file())

    def test_agent_entrypoint_is_short_and_navigable(self) -> None:
        content = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(content.splitlines()), 120)
        self.assertIn("docs/README.md", content)
        self.assertIn("ARCHITECTURE.md", content)

    def test_security_baseline_has_critical_controls(self) -> None:
        content = (ROOT / "docs/SECURITY.md").read_text(encoding="utf-8")
        for phrase in ("最小权限", "跨租户", "只读", "参数绑定", "脱敏"):
            with self.subTest(control=phrase):
                self.assertIn(phrase, content)


if __name__ == "__main__":
    unittest.main()
