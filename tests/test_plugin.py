#!/usr/bin/env python3
"""Tests for plugin manifests, layout guards, and Antigravity validation."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLAUDE_MANIFEST = ROOT / ".claude-plugin/plugin.json"
AGY_MANIFEST = ROOT / ".antigravity-plugin/plugin.json"
SKILL_MD = ROOT / "skills/codex-base-review/SKILL.md"
RUBRIC_MD = ROOT / "skills/codex-base-review/references/rubric.md"
README_MD = ROOT / "README.md"
NOTICE_FILE = ROOT / "NOTICE"

AGY_ALLOWED_KEYS = {
    "$schema",
    "name",
    "displayName",
    "description",
    "version",
    "disabled",
    "logo",
    "suggestedPrompts",
    "skills",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "extensions",
}


class PluginManifestTests(unittest.TestCase):
    def test_antigravity_manifest_schema_and_parity(self) -> None:
        self.assertTrue(AGY_MANIFEST.is_file(), f"missing {AGY_MANIFEST}")
        agy_data = json.loads(AGY_MANIFEST.read_text(encoding="utf-8"))
        claude_data = json.loads(CLAUDE_MANIFEST.read_text(encoding="utf-8"))

        self.assertIsInstance(agy_data, dict)
        unknown_keys = set(agy_data) - AGY_ALLOWED_KEYS
        self.assertEqual(unknown_keys, set(), f"unexpected manifest keys: {sorted(unknown_keys)}")
        self.assertEqual(
            agy_data.get("$schema"),
            "https://antigravity.google/schemas/v1/plugin.json",
        )

        for field in ("name", "version", "displayName", "description", "author", "repository", "license"):
            self.assertEqual(agy_data.get(field), claude_data.get(field), f"mismatch on {field}")
        self.assertRegex(str(agy_data.get("version", "")), r"^\d+\.\d+\.\d+$")

        self.assertIn("antigravity", agy_data.get("keywords", []))
        self.assertIn("antigravity", claude_data.get("keywords", []))

        prompts = agy_data.get("suggestedPrompts")
        self.assertIsInstance(prompts, list)
        self.assertGreaterEqual(len(prompts), 1)
        self.assertLessEqual(len(prompts), 3)
        for item in prompts:
            self.assertIsInstance(item, str)
            self.assertTrue(item.strip(), "suggestedPrompts entries must be non-empty")

    def test_layout_guards(self) -> None:
        self.assertFalse((ROOT / "agents").exists(), "root agents/ collides with Claude Code")

        skill_text = SKILL_MD.read_text(encoding="utf-8")
        match = re.match(r"\A---\r?\n.*?\r?\n---\r?\n", skill_text, flags=re.DOTALL)
        self.assertIsNotNone(match, "SKILL.md must start with YAML frontmatter")
        assert match is not None
        body = skill_text[match.end() :]
        self.assertLess(len(body.encode("utf-8")), 24_000, "SKILL.md body exceeds agy 24,000-byte ceiling")

        rubric_text = RUBRIC_MD.read_text(encoding="utf-8").strip()
        self.assertTrue(rubric_text.startswith("# Review guidelines:"))
        self.assertTrue(rubric_text.endswith("* Do not generate a PR fix."))

    def test_skill_md_covers_all_hosts_and_agy_constraints(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        for token in (
            "Task",
            "spawn_subagent",
            "spawn_agent",
            "invoke_subagent",
            "TypeName",
            '"self"',
            "Role",
            "`inherit`",
            "`flash_lite`",
            "`flash`",
            "`pro`",
            "send_message",
            "<skills>",
            "BypassSandbox",
        ):
            self.assertIn(token, text, f"missing expected contract token {token!r} in SKILL.md")
        lowered = text.lower()
        self.assertTrue(
            "without polling" in lowered or "do not poll" in lowered,
            "SKILL.md must instruct Antigravity orchestrator to wait without polling",
        )

    def test_provenance_sha_and_agy_docs_in_sync(self) -> None:
        readme = README_MD.read_text(encoding="utf-8")
        notice = NOTICE_FILE.read_text(encoding="utf-8")

        self.assertIn("57a86aa4a6", readme)
        self.assertIn("57a86aa4a6", notice)
        self.assertNotIn("fcf05456bb", readme)
        self.assertNotIn("fcf05456bb", notice)

        self.assertIn("agy plugin install https://github.com/zinin/codex-base-review", readme)
        for tier in ("inherit", "flash_lite", "flash", "pro"):
            self.assertIn(f"`{tier}`", readme, f"README.md missing Antigravity model tier `{tier}`")

    @unittest.skipUnless(shutil.which("agy"), "agy CLI not installed")
    def test_agy_plugin_validate_strict(self) -> None:
        agy = shutil.which("agy")
        assert agy is not None
        result = subprocess.run(
            [agy, "plugin", "validate", str(ROOT), "--strict"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode,
            0,
            f"agy plugin validate --strict failed:\n{result.stdout}\n{result.stderr}",
        )


if __name__ == "__main__":
    unittest.main()
