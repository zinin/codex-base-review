# Antigravity (`agy`) Support & Upstream Codex Parity

## Intent

Run `/codex-base-review` natively inside Google Antigravity (`agy` CLI and App) against a base branch (explicit such as `master`, or auto-detected) with the same Codex PR-style review behavior already available in Claude Code, Grok, and Codex, and verify parity with current upstream `openai/codex`.

## Goals, Non-Goals, Anti-Goals

- **Goals:**
  - Ship a native Antigravity plugin manifest (`.antigravity-plugin/plugin.json`) that passes `agy plugin validate . --strict`.
  - Update `skills/codex-base-review/SKILL.md` for first-class Antigravity execution (`SKILL_DIR` resolution, argument parsing, `invoke_subagent` dispatch, `Model` tier validation, reactive wait without polling, sandbox expectations).
  - Fix the minor `USER_PROMPT_BACKUP` quote/parenthesis typo in `skills/codex-base-review/scripts/merge_base.py` to match upstream `codex-rs/prompts/src/review_request.rs`, and refresh the verified `openai/codex` commit SHA (`57a86aa4a6`, 2026-12-06) in `README.md` and `NOTICE`.
  - Document Antigravity installation and usage in `README.md` and record changes under `## [Unreleased]` in `CHANGELOG.md`.
  - Add tests covering `USER_PROMPT_BACKUP`, manifest parity between `.claude-plugin/plugin.json` and `.antigravity-plugin/plugin.json`, and `agy plugin validate . --strict` (when `agy` is installed).
- **Non-goals:**
  - Adding other Codex `/review` modes (`uncommitted`, `commit`, `custom`), posting GitHub reviews, or editing reviewed code.
  - Modifying `skills/codex-base-review/references/rubric.md` (verified byte-identical to upstream `openai/codex` `main` at `57a86aa4a6`).
  - Running `merge_base.py` outside `agy`'s terminal sandbox (`BypassSandbox: true`) just to enable `gh pr view`.
  - Bumping the release version beyond `0.1.0`, tagging a release, or modifying the separate `zinin/agent-plugins` marketplace repository.
- **Anti-goals:**
  - Regressing Claude Code, Grok, or Codex behavior (for example, introducing a root `agents/` directory with `agy`-only tool names that Claude Code auto-discovers).
  - Passing arbitrary/invalid model slugs to `invoke_subagent` on `agy` or polling subagents in a loop.
  - Committing the pre-existing untracked `docs/session-transfer-2026-09-17-204913.md`.

## Constraints & Upstream Findings

- **Upstream `openai/codex` check (`fcf05456bb` → `57a86aa4a6`, 2026-12-06):** `codex-rs/prompts/templates/review/rubric.md` (byte-identical), `codex-rs/prompts/src/review_request.rs`, `codex-rs/git-utils/src/branch.rs`, `codex-rs/protocol/src/review_format.rs`, and the TUI `/review` base-branch path are unchanged. Only our local `USER_PROMPT_BACKUP` in `merge_base.py` differed slightly (single quotes and missing closing `)` around the `git merge-base` example).
- **`agy` subagent model enum:** `invoke_subagent` only accepts `Model` in `{"inherit", "flash_lite", "flash", "pro"}` (no arbitrary model slugs and no effort parameter; omitting `Model` or passing `"inherit"` inherits the session model and effort).
- **`agy` async subagents:** `invoke_subagent` runs in the background and notifies the parent via reactive wakeup; the orchestrator must end its turn without polling.
- **`agy` terminal sandbox:** `.git` is read-only and outbound network / `~/.config/gh` are blocked. Read-only git commands in `merge_base.py` and `git diff <merge-base>` in the reviewer work cleanly inside the sandbox; optional `gh pr view` silently returns `None` and falls back to `reflog` → `origin/HEAD` → `nearest-fork`.

## Approaches

1. **Native multi-host plugin + `invoke_subagent(TypeName: "self")` (picked):** Add `.antigravity-plugin/plugin.json` and extend `SKILL.md` with explicit Antigravity instructions, matching the layout of `build-forge`, `atlassian-scout`, and `herdr-review`. Keeps one verbatim `rubric.md`, works uniformly across `agy` CLI and App, and avoids cross-host plugin conflicts. Trade-off: reviewer read-only discipline relies on the prompt (`Do not modify files`) rather than a tool allowlist.
2. **Bundled custom `agy` subagent (`agents/codex-reviewer.md`) with restricted `tools:` (rejected):** Blocks `write_file`/`edit_file` at the tool level (while still needing `run_command` for `git diff`), but a root `agents/` folder collides with Claude Code's agent auto-discovery, carries `agy`'s known unmapped-tool hang risk across surfaces, and complicates `rubric.md`'s verbatim Apache-2.0 provenance.
3. **`TypeName: "research"` or `define_subagent(EnableWriteTools: false)` (rejected):** `research` does not guarantee shell `run_command` for `git diff` and includes web search (which Codex disables during review); `define_subagent(EnableWriteTools: false)` disables `run_command` as well.

## Design

### 1. Plugin manifests
- Create `.antigravity-plugin/plugin.json` with `"$schema": "https://antigravity.google/schemas/v1/plugin.json"`, `"name": "codex-base-review"`, `"version": "0.1.0"`, `"displayName": "Codex Base Review"`, matching `description`/`author`/`repository`/`license`, `"keywords"` including `"antigravity"`, and up to 3 `"suggestedPrompts"` (e.g. `"/codex-base-review"`, `"/codex-base-review master"`, `"/codex-base-review main"`).
- Add `"antigravity"` to `"keywords"` in `.claude-plugin/plugin.json` (keep `"version": "0.1.0"`).

### 2. Skill (`skills/codex-base-review/SKILL.md`)
- **Arguments:** Parse up to two tokens from the user's invocation text (`$ARGUMENTS` where substituted, or the text after the slash command in Antigravity / Grok / Codex). On Antigravity, when a model token is given, accept only `invoke_subagent`'s valid `Model` enum tiers (`inherit`, `flash_lite`, `flash`, `pro`); if a non-ref token is not one of those tiers, stop and report the valid tiers (also noting it may be a misspelled branch name) instead of calling `invoke_subagent`.
- **Setup & sandbox:** Resolve `SKILL_DIR` from `${CLAUDE_SKILL_DIR}` when expanded, otherwise from this `SKILL.md`'s path in `<skills>`. Invoke `python3 <SKILL_DIR>/scripts/merge_base.py` using literal absolute paths (no shell variables or `$(...)`) inside the standard sandbox; note that optional `gh pr view` auto-detection falls back to local git heuristics in a networkless sandbox.
- **Reviewer spawn (Antigravity):** Call `invoke_subagent` with `TypeName: "self"`, `Role: "Base-Branch Code Reviewer"`, `Model` only if the user explicitly specified a valid tier (otherwise omit `Model` / inherit), and `Prompt` = verbatim `references/rubric.md` + `---` + verbatim `user_prompt` + `Do not invoke skills or slash commands. Do not modify files.`. End the turn without polling and wait for the reply.
- **Presentation:** Keep `ReviewOutputEvent` JSON parsing (raw or first `{` to last `}` fallback) and make the effort/model summary host-accurate (session-inherited effort on every host; Grok-specific clamping wording scoped to Grok).

### 3. Helper script (`skills/codex-base-review/scripts/merge_base.py`)
- Fix `USER_PROMPT_BACKUP` to match upstream `BASE_BRANCH_PROMPT_BACKUP` verbatim (using Python `.format` placeholders):
  `e.g. (\`git merge-base HEAD "$(git rev-parse --abbrev-ref "{branch}@{{upstream}}")"\`), then run`

### 4. Documentation & tests
- Update `README.md` with Antigravity (`agy` CLI & App) installation (`agy plugin install https://github.com/zinin/codex-base-review`, local path, `~/.gemini/config/plugins/` / `.agents/plugins/`, uninstall+reinstall to upgrade), invocation (`/codex-base-review:codex-base-review` or `/codex-base-review`), `Model` tier behavior, sandbox note for optional `gh`, and updated Codex commit `57a86aa4a6`.
- Update `NOTICE` to `57a86aa4a6` and add an `## [Unreleased]` entry in `CHANGELOG.md`.
- Add unit tests verifying `USER_PROMPT` / `USER_PROMPT_BACKUP` exact upstream parity, manifest parity and schema constraints, and `agy plugin validate . --strict` (skipped via `unittest.skipUnless(shutil.which("agy"), ...)` when `agy` is absent).

## Left to the Builder

- Exact prose wording in `SKILL.md` and `README.md` (keep `SKILL.md` concise and well under `agy`'s 24 KB limit).
- Organizing the new manifest/validation tests in `tests/test_plugin.py` or `tests/test_merge_base.py`, as long as `python3 -m unittest discover -s tests` runs everything.
