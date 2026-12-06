# Changelog

All notable changes to codex-base-review will be documented here.

## [Unreleased]

## [0.2.0] - 2026-12-06

### Added
- Native Google Antigravity (`agy` CLI and App) support: `.antigravity-plugin/plugin.json`
  manifest, `"antigravity"` keyword in `.claude-plugin/plugin.json`, and `README.md`
  install/usage instructions.
- Antigravity orchestration in `SKILL.md`: `invoke_subagent` with `TypeName: "self"`,
  `Model` enum tier validation (`inherit`, `flash_lite`, `flash`, `pro`) with fail-fast on
  unknown non-ref tokens, `<skills>` fallback for `SKILL_DIR`, `send_message` JSON handoff,
  reactive waiting without polling, and standard-sandbox helper execution.
- Codex CLI install/usage instructions (`zinin/agent-plugins` catalog) and Apache-2.0
  provenance/attribution (`NOTICE`, `third_party/codex/LICENSE`).
- Automated plugin tests in `tests/test_plugin.py` (manifest schema/parity, layout and
  24 KB body ceiling guards, cross-host `SKILL.md` contract checks, provenance SHA parity,
  and `agy plugin validate . --strict` when `agy` is installed).

### Fixed
- `USER_PROMPT_BACKUP` in `scripts/merge_base.py` now matches upstream Codex
  `BASE_BRANCH_PROMPT_BACKUP` verbatim (double quotes around `"{branch}@{upstream}"` and
  closing parenthesis before `, then run`); verified upstream Codex parity at commit
  `57a86aa4a6`.

## [0.1.0] - 2026-09-17

### Added
- Initial release: Codex-style base-branch (PR Style) review as a marketplace plugin.
- `codex-base-review` skill — orchestrator resolves merge-base, spawns a child with
  Codex's review rubric, and presents JSON findings. Does not modify files or post
  GitHub reviews.
- `scripts/merge_base.py` — Codex `merge_base_with_head` (prefer upstream when it is
  ahead) plus auto-detect of the branch this one was cut from.
- `references/rubric.md` — verbatim copy of Codex `review/rubric.md`.

### Fixed
- Auto-detect no longer treats `origin/<current-branch>` from reflog (`Created from
  refs/remotes/origin/<same>`) as the PR base. That is the tracking branch; the helper
  skips same-name refs and prefers `origin/HEAD` when that range is non-empty.
- Helper reports `empty: true` when `git diff <merge-base>` has no tracked changes.
  The orchestrator must not spawn a reviewer for an empty range.
