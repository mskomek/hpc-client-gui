"""Startup notices read as user documentation, not raw Markdown or release logs (F1/F2)."""

from __future__ import annotations

import re

from hpc_gui.services.changelog import chronological_changelog, load_changelog_text
from hpc_gui.services.markdown_plaintext import markdown_to_plain


def test_markdown_markup_is_rendered_as_plain_text():
    text = markdown_to_plain(
        "# Quick Start\n\n> An **unofficial** GUI.\n\n## First run\n"
        "1. **Connect**\n   - Run `sbatch job.sh` and see [Help](HELP.md).\n"
    )

    assert "QUICK START" in text and "FIRST RUN" in text
    assert "• Run sbatch job.sh and see Help." in text
    assert "An unofficial GUI." in text
    assert not re.search(r"\*\*|`|^#|\]\(", text, re.MULTILINE)


def test_bundled_welcome_has_no_markdown_noise():
    from hpc_gui.core.resources import read_doc_text

    for name in ("WELCOME_en.md", "WELCOME_tr.md"):
        text = markdown_to_plain(read_doc_text(name))
        assert text
        assert "**" not in text and "`" not in text
        assert not re.search(r"^#", text, re.MULTILINE)


def test_whats_new_has_no_internal_release_engineering_notes():
    text = chronological_changelog(load_changelog_text())

    for marker in ("NO-GO", "freeze reference", "smoke receipt", "sidecar", "HEAD `"):
        assert marker not in text
    assert not re.search(r"\bW\d+(\.\d+)? (report|freeze|summary)", text)
    assert not re.search(r"\b[0-9A-F]{64}\b", text)
