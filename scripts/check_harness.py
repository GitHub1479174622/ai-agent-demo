"""Validate Harness docs, entrypoint size, and local Markdown links."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "AGENTS.md", "ARCHITECTURE.md", "docs/README.md", "docs/PRODUCT.md",
    "docs/SECURITY.md", "docs/QUALITY_SCORE.md", "docs/PLANS.md",
    "docs/design-docs/core-beliefs.md", "docs/exec-plans/tech-debt-tracker.md",
)
LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")


def main() -> int:
    errors: list[str] = []
    for relative in REQUIRED:
        if not (ROOT / relative).is_file():
            errors.append(f"缺少必需文件：{relative}")

    entrypoint = ROOT / "AGENTS.md"
    if entrypoint.is_file():
        count = len(entrypoint.read_text(encoding="utf-8").splitlines())
        if count > 120:
            errors.append(f"AGENTS.md 过长：{count} 行（上限 120 行）")

    for markdown in ROOT.rglob("*.md"):
        if any(part in {".git", ".venv", "node_modules"} for part in markdown.parts):
            continue
        for target in LINK_RE.findall(markdown.read_text(encoding="utf-8")):
            target = target.strip()
            if target.startswith(("https://", "http://", "mailto:", "#")):
                continue
            path_part = target.split("#", maxsplit=1)[0]
            if path_part and not (markdown.parent / path_part).resolve().exists():
                errors.append(f"本地链接不存在：{markdown.relative_to(ROOT)} -> {target}")

    if errors:
        print("Harness 检查失败：")
        for error in errors:
            print(f"- {error}")
        return 1
    print("Harness 检查通过：必需文档、入口长度和本地 Markdown 链接有效。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
