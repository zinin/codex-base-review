# Antigravity (`agy`) Support Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add native Google Antigravity (`agy` CLI and App) plugin support to `codex-base-review` and sync upstream `openai/codex` provenance (`57a86aa4a6`).

**Architecture:** Keep the multi-host repository layout used by `build-forge`, `atlassian-scout`, and `herdr-review`: ship `.antigravity-plugin/plugin.json` alongside `.claude-plugin/plugin.json`, extend the single `skills/codex-base-review/SKILL.md` with explicit Antigravity `invoke_subagent(TypeName: "self")` dispatch and `Model` enum validation, fix a minor `USER_PROMPT_BACKUP` syntax mismatch in `scripts/merge_base.py`, and cover manifest/prompt/validation invariants with stdlib `unittest`.

**Tech Stack:** Python 3 (stdlib `unittest`, `json`, `subprocess`, `shutil`, `importlib`), Markdown (`SKILL.md`, `README.md`, `CHANGELOG.md`), JSON plugin manifests, `agy plugin validate --strict`.

**Spec:** `docs/superpowers/specs/2026-12-06-agy-support-design.md`

## Global Constraints

- Keep `skills/codex-base-review/references/rubric.md` completely untouched (verified byte-identical to `openai/codex` `main` at `57a86aa4a6`).
- Do not add a root `agents/` directory (collides with Claude Code auto-discovery).
- Keep version `"0.1.0"` synchronized in both `.claude-plugin/plugin.json` and `.antigravity-plugin/plugin.json`; log changes under `## [Unreleased]` in `CHANGELOG.md`.
- Keep `skills/codex-base-review/SKILL.md` body strictly under `24,000` bytes (`agy` preloaded body ceiling).
- Do not break existing Claude Code (`Task`), Grok (`spawn_subagent`), or Codex (`spawn_agent`) instructions.
- Keep `merge_base.py` stdlib-only and runnable inside `agy`'s default terminal sandbox (no `BypassSandbox: true` required).
- Never stage or commit the pre-existing untracked `docs/session-transfer-2026-09-17-204913.md`; always `git add` explicit paths.

## Review Focus

1. **Unrelated git histories (`merge_base_sha is None`):** `merge_base.py --branch <other>` on an orphan branch with no common ancestor must exit 0, emit `merge_base_sha: null` and `empty: false`, and render `USER_PROMPT_BACKUP` matching upstream `codex-rs/prompts/src/review_request.rs` verbatim (double-quoted `"{branch}@{upstream}"` and closing `)` before `, then run`) — pinned by Task 1.
2. **Manifest schema & cross-manifest drift:** `.antigravity-plugin/plugin.json` must obey Antigravity's `additionalProperties: false` schema (`$schema`, `1..=3` non-empty `suggestedPrompts`, `"antigravity"` keyword) and stay in sync with `.claude-plugin/plugin.json` on `name`, `version`, `displayName`, `description`, `author`, `repository`, and `license` — pinned by Task 2.
3. **`agy` plugin validation & layout safety:** `agy plugin validate . --strict` must pass with 0 errors and 0 warnings, no root `agents/` folder may exist, and `SKILL.md` body must stay under `24,000` bytes — pinned by Tasks 2 and 3.
4. **Invalid `Model` token / mistyped branch on `agy`:** `SKILL.md` must explicitly restrict Antigravity `Model` values to `inherit`, `flash_lite`, `flash`, `pro`, default to omitting `Model` / `"inherit"`, and fail fast on any unknown non-ref token instead of passing it to `invoke_subagent` — pinned by Task 3.
5. **Cross-host dispatch & provenance alignment:** `SKILL.md` must keep Claude Code (`Task`), Grok (`spawn_subagent`), Codex (`spawn_agent`), and Antigravity (`invoke_subagent`, `TypeName: "self"`, reactive wait without polling, `<skills>` `SKILL_DIR` resolution, sandboxed `merge_base.py`); `README.md` and `NOTICE` must cite the exact same upstream Codex commit (`57a86aa4a6`) — pinned by Tasks 3 and 4.

---

## File Structure

- Modify `skills/codex-base-review/scripts/merge_base.py` — fix `USER_PROMPT_BACKUP` to match upstream `BASE_BRANCH_PROMPT_BACKUP`.
- Modify `tests/test_merge_base.py` — add prompt-parity and unrelated-histories tests for `merge_base.py`.
- Create `.antigravity-plugin/plugin.json` — native Antigravity plugin manifest.
- Modify `.claude-plugin/plugin.json` — add `"antigravity"` to `keywords`.
- Create `tests/test_plugin.py` — manifest schema/parity, layout/size guards, `SKILL.md` cross-host contract assertions, provenance SHA parity, and `agy plugin validate . --strict`.
- Modify `skills/codex-base-review/SKILL.md` — add Antigravity argument parsing, `SKILL_DIR` fallback, sandbox note, `invoke_subagent` dispatch, and host-accurate output summary.
- Modify `README.md`, `NOTICE`, `CHANGELOG.md` — document Antigravity install/usage, bump verified upstream Codex SHA to `57a86aa4a6`, and record `[Unreleased]` notes.

---

### Task 1: Fix `USER_PROMPT_BACKUP` upstream parity in `merge_base.py`

**Files:**
- Modify: `skills/codex-base-review/scripts/merge_base.py:18-24`
- Test: `tests/test_merge_base.py`

**Interfaces:**
- Consumes: `build_user_prompt(branch: str, merge_base_sha: str | None) -> str` and CLI `merge_base.py --repo <dir> --branch <ref>` in `skills/codex-base-review/scripts/merge_base.py`.
- Produces: Upstream-exact `USER_PROMPT` and `USER_PROMPT_BACKUP` output verified for both common-ancestor and unrelated-history repositories.

- [ ] **Step 1: Write failing tests in `tests/test_merge_base.py`**

Load `merge_base.py` via `importlib.util` in `tests/test_merge_base.py` and add two tests to `MergeBaseTests`:

```python
def test_build_user_prompt_matches_upstream_codex_templates(self) -> None:
    mod = load_merge_base_module()
    self.assertEqual(
        mod.build_user_prompt("main", "abc1234"),
        "Review the code changes against the base branch 'main'. "
        "The merge base commit for this comparison is abc1234. "
        "Run `git diff abc1234` to inspect the changes relative to main. "
        "Provide prioritized, actionable findings.",
    )
    self.assertEqual(
        mod.build_user_prompt("main", None),
        "Review the code changes against the base branch 'main'. "
        "Start by finding the merge diff between the current branch and main's upstream "
        'e.g. (`git merge-base HEAD "$(git rev-parse --abbrev-ref "main@{upstream}")"`), '
        "then run `git diff` against that SHA to see what changes we would merge into the "
        "main branch. Provide prioritized, actionable findings.",
    )

def test_unrelated_histories_uses_backup_prompt(self) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "repo"
        repo.mkdir()
        init_repo(repo)
        (repo / "a.txt").write_text("base\n", encoding="utf-8")
        run(repo, ["git", "add", "a.txt"])
        run(repo, ["git", "commit", "-m", "develop commit"])
        run(repo, ["git", "checkout", "--orphan", "unrelated"])
        run(repo, ["git", "rm", "-rf", "."])
        (repo / "b.txt").write_text("other\n", encoding="utf-8")
        run(repo, ["git", "add", "b.txt"])
        run(repo, ["git", "commit", "-m", "unrelated commit"])

        code, payload = helper(repo, ["--branch", "develop"])
        self.assertEqual(code, 0, payload)
        assert isinstance(payload, dict)
        self.assertEqual(payload["base_branch"], "develop")
        self.assertEqual(payload["detection"], "explicit")
        self.assertIsNone(payload["merge_base_sha"])
        self.assertFalse(payload["empty"])
        self.assertIn(
            '(`git merge-base HEAD "$(git rev-parse --abbrev-ref "develop@{upstream}")"`), then run',
            payload["user_prompt"],
        )
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests/test_merge_base.py -v`
Expected: FAIL in `test_build_user_prompt_matches_upstream_codex_templates` and `test_unrelated_histories_uses_backup_prompt` because `USER_PROMPT_BACKUP` currently has single quotes around `main@{upstream}` and lacks `)` before `, then run`.

- [ ] **Step 3: Fix `USER_PROMPT_BACKUP` in `skills/codex-base-review/scripts/merge_base.py:18-24`**

Update lines 18–24 so `USER_PROMPT_BACKUP` matches upstream `BASE_BRANCH_PROMPT_BACKUP` verbatim (with Python `.format` placeholders):

```python
USER_PROMPT_BACKUP = (
    "Review the code changes against the base branch '{branch}'. "
    "Start by finding the merge diff between the current branch and {branch}'s upstream "
    'e.g. (`git merge-base HEAD "$(git rev-parse --abbrev-ref "{branch}@{{upstream}}")"`), '
    "then run `git diff` against that SHA to see what changes we would merge into the "
    "{branch} branch. Provide prioritized, actionable findings."
)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests/test_merge_base.py -v`
Expected: All 5 tests in `tests/test_merge_base.py` PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/codex-base-review/scripts/merge_base.py tests/test_merge_base.py
git commit -m "Fix USER_PROMPT_BACKUP syntax to match upstream Codex"
```

---

### Task 2: Add `.antigravity-plugin/plugin.json` and plugin validation tests

**Files:**
- Create: `.antigravity-plugin/plugin.json`
- Modify: `.claude-plugin/plugin.json:9`
- Create: `tests/test_plugin.py`

**Interfaces:**
- Consumes: `.claude-plugin/plugin.json` schema fields (`name`, `version`, `displayName`, `description`, `author`, `repository`, `license`, `keywords`).
- Produces: Valid `.antigravity-plugin/plugin.json` passing `agy plugin validate . --strict`, and `tests/test_plugin.py` (`PluginManifestTests`) extended by Tasks 3 and 4.

- [ ] **Step 1: Write failing plugin manifest & validation tests in `tests/test_plugin.py`**

Create `tests/test_plugin.py` with `PluginManifestTests` checking:
- `test_antigravity_manifest_schema_and_parity`:
  - `.antigravity-plugin/plugin.json` exists and parses as a JSON object.
  - Allowed keys are a subset of `{"$schema", "name", "displayName", "description", "version", "disabled", "logo", "suggestedPrompts", "skills", "author", "homepage", "repository", "license", "keywords", "extensions"}`.
  - `$schema == "https://antigravity.google/schemas/v1/plugin.json"`.
  - Shared fields (`name`, `version`, `displayName`, `description`, `author`, `repository`, `license`) equal `.claude-plugin/plugin.json`, with `version == "0.1.0"`.
  - `"antigravity"` is in `keywords` of both manifests.
  - `suggestedPrompts` is a list of `1..=3` non-empty strings.
- `test_layout_guards`:
  - `(ROOT / "agents").exists()` is `False`.
  - `skills/codex-base-review/SKILL.md` Markdown body (text after closing frontmatter `---`) is `< 24_000` UTF-8 bytes.
  - `skills/codex-base-review/references/rubric.md` starts with `# Review guidelines:` and ends with `* Do not generate a PR fix.`.
- `test_agy_plugin_validate_strict` (decorated with `@unittest.skipUnless(shutil.which("agy"), "agy CLI not installed")`):
  - Runs `[shutil.which("agy"), "plugin", "validate", str(ROOT), "--strict"]` and asserts `returncode == 0` with stdout+stderr in failure message.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests/test_plugin.py -v`
Expected: FAIL in `test_antigravity_manifest_schema_and_parity` (missing `.antigravity-plugin/plugin.json`) and `test_agy_plugin_validate_strict` (if `agy` is installed: `no plugin.json found`).

- [ ] **Step 3: Create `.antigravity-plugin/plugin.json` and update `.claude-plugin/plugin.json`**

Create `.antigravity-plugin/plugin.json` with exact fields:
- `"$schema": "https://antigravity.google/schemas/v1/plugin.json"`
- `"name": "codex-base-review"`
- `"version": "0.1.0"`
- `"displayName": "Codex Base Review"`
- `"description": "Codex-style PR review against the branch this one was cut from: merge-base diff, defect-first rubric, JSON findings"`
- `"suggestedPrompts": ["/codex-base-review", "/codex-base-review master", "/codex-base-review main"]`
- `"author": { "name": "Alexander V. Zinin", "email": "azinin@gmail.com", "url": "https://github.com/zinin" }`
- `"repository": "https://github.com/zinin/codex-base-review"`
- `"license": "MIT"`
- `"keywords": ["antigravity", "claude-code", "grok", "codex", "code-review", "merge-base", "pr-review"]`

Update `.claude-plugin/plugin.json` line 9 to include `"antigravity"` in `"keywords"`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest discover -s tests -v`
Expected: All tests in `tests/test_merge_base.py` and `tests/test_plugin.py` (including `test_agy_plugin_validate_strict`) PASS.

- [ ] **Step 5: Commit**

```bash
git add .antigravity-plugin/plugin.json .claude-plugin/plugin.json tests/test_plugin.py
git commit -m "Add Antigravity plugin manifest and validation tests"
```

---

### Task 3: Adapt `SKILL.md` for Antigravity (`agy`)

**Files:**
- Modify: `skills/codex-base-review/SKILL.md:14-91`
- Test: `tests/test_plugin.py`

**Interfaces:**
- Consumes: `PluginManifestTests` in `tests/test_plugin.py`; helper JSON contract (`base_branch`, `merge_base_sha`, `user_prompt`, `detection`, `empty`) from `skills/codex-base-review/scripts/merge_base.py`.
- Produces: Cross-host `skills/codex-base-review/SKILL.md` supporting Claude Code, Antigravity (`agy` CLI & App), Grok, and Codex, validated by `tests/test_plugin.py` and `agy plugin validate . --strict`.

- [ ] **Step 1: Add failing `SKILL.md` contract test in `tests/test_plugin.py`**

Add `test_skill_md_covers_all_hosts_and_agy_constraints` to `PluginManifestTests` asserting that `skills/codex-base-review/SKILL.md` contains:
- All four subagent dispatch tools: `Task`, `spawn_subagent`, `spawn_agent`, `invoke_subagent`.
- Antigravity dispatch details: `TypeName`, `"self"`, `Role`, and all four `Model` enum values (`inherit`, `flash_lite`, `flash`, `pro`).
- `SKILL_DIR` fallback wording referencing `<skills>` (not relying solely on `${CLAUDE_SKILL_DIR}` or `$ARGUMENTS`).
- Non-polling wait guidance for Antigravity (`without polling` or `do not poll`).
- Sandbox expectation for `merge_base.py` (`BypassSandbox` not required / standard sandbox).

- [ ] **Step 2: Run tests to verify the new test fails**

Run: `python3 -m unittest tests/test_plugin.py -v`
Expected: FAIL in `test_skill_md_covers_all_hosts_and_agy_constraints` because `SKILL.md` does not yet mention `invoke_subagent`, `flash_lite`, `<skills>`, or sandbox handling.

- [ ] **Step 3: Update `skills/codex-base-review/SKILL.md`**

Edit `skills/codex-base-review/SKILL.md` while keeping the YAML frontmatter, core principle, empty-range stop, verbatim rubric/user-prompt format, and JSON parsing contract intact:
- **Arguments:** Parse up to two tokens from the invocation arguments (`$ARGUMENTS` where expanded, or the text after the slash command in Antigravity, Grok, and Codex). Keep the 0/1/2-token table. Clarify model & effort handling per host:
  - Pass a model override only when the user named one; never pass effort (the child inherits the session `/effort`; on Grok it is clamped to that model's `reasoning_efforts`).
  - **Antigravity (`agy`):** `invoke_subagent`'s `Model` accepts only `inherit`, `flash_lite`, `flash`, or `pro`. Omit `Model` (or pass `"inherit"`) when the user did not name a model. If a non-ref token is not one of those four values, stop immediately, list the valid tiers, and note that the token may be a misspelled branch name — never pass an arbitrary slug to `invoke_subagent`.
- **Setup:**
  - Define `SKILL_DIR` as `${CLAUDE_SKILL_DIR}` when pre-expanded by the harness, otherwise the directory of this `SKILL.md` resolved from its path in `<skills>`.
  - Keep literal absolute paths (`python3 <SKILL_DIR>/scripts/merge_base.py`, no shell variables or `$(...)`) so prefix-matching approval rules apply.
  - Note for Antigravity: run `merge_base.py` inside the standard terminal sandbox (do not pass `BypassSandbox: true`); local git works cleanly there, and optional `gh pr view` silently falls back to `reflog` → `origin/HEAD` → `nearest-fork` without network/auth.
- **Spawn the reviewer:**
  - Add Antigravity (`agy` CLI & App): `invoke_subagent` with `TypeName: "self"`, `Role: "Base-Branch Code Reviewer"`, `Model` only when the user named a valid tier (`inherit`, `flash_lite`, `flash`, `pro`), otherwise omitted, and `Prompt` assembled identically (verbatim `references/rubric.md`, `---`, verbatim `user_prompt`, plus `Do not invoke skills or slash commands. Do not modify files.`). End the turn without polling and wait for the subagent's reply.
  - Keep Claude Code (`Task`), Grok (`spawn_subagent`), and Codex (`spawn_agent`) with `subagent_type` / agent type `general-purpose` and `description: [reviewer] base-branch vs <base_branch>`.
- **After the child returns:** Keep the `ReviewOutputEvent` JSON parse rule (raw or first `{` to last `}` fallback) and 4-item presentation list (noting child model — or inherited session model — and inherited session effort).
- **Common mistakes:** Add concise rows for Antigravity (polling `invoke_subagent` in a loop; passing an unsupported model slug instead of failing fast).

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest discover -s tests -v`
Expected: All tests pass, including `test_skill_md_covers_all_hosts_and_agy_constraints`, body `< 24_000` bytes check, and `test_agy_plugin_validate_strict`.

- [ ] **Step 5: Commit**

```bash
git add skills/codex-base-review/SKILL.md tests/test_plugin.py
git commit -m "Adapt SKILL.md for Antigravity subagent dispatch and model tiers"
```

---

### Task 4: Update `README.md`, `NOTICE`, and `CHANGELOG.md` and verify provenance parity

**Files:**
- Modify: `README.md`
- Modify: `NOTICE:11`
- Modify: `CHANGELOG.md:5-7`
- Test: `tests/test_plugin.py`

**Interfaces:**
- Consumes: `PluginManifestTests` in `tests/test_plugin.py`; verified upstream `openai/codex` commit SHA `57a86aa4a6` (2026-12-06).
- Produces: Up-to-date user documentation and provenance files checked by `tests/test_plugin.py`.

- [ ] **Step 1: Add failing provenance & docs test in `tests/test_plugin.py`**

Add `test_provenance_sha_and_agy_docs_in_sync` to `PluginManifestTests` asserting:
- Both `README.md` and `NOTICE` contain `"57a86aa4a6"` and neither still cites `"fcf05456bb"`.
- `README.md` contains `"agy plugin install https://github.com/zinin/codex-base-review"` and mentions the Antigravity `Model` tiers (`inherit`, `flash_lite`, `flash`, `pro`).

- [ ] **Step 2: Run tests to verify the new test fails**

Run: `python3 -m unittest tests/test_plugin.py -v`
Expected: FAIL in `test_provenance_sha_and_agy_docs_in_sync` because `README.md` and `NOTICE` still reference `fcf05456bb` and omit `agy plugin install`.

- [ ] **Step 3: Update `README.md`, `NOTICE`, and `CHANGELOG.md`**

- `README.md`:
  - Update opening line to include Antigravity (`agy`): `Claude Code / Antigravity (\`agy\`) / Grok / Codex plugin: ...`
  - Under `## Install`, add an Antigravity (`agy` CLI and App) block:
    ```bash
    agy plugin install https://github.com/zinin/codex-base-review
    # or from a local checkout:
    agy plugin install /path/to/codex-base-review
    ```
    Note automatic sync to Antigravity App, manual plugin directories (`~/.gemini/config/plugins/codex-base-review`, `.agents/plugins/codex-base-review`), and upgrade via `agy plugin uninstall codex-base-review` followed by reinstall.
  - Under `## Usage`, mention that Antigravity exposes `/codex-base-review` (or `/codex-base-review:codex-base-review`), that `[model]` on Antigravity accepts only `invoke_subagent` tiers (`inherit`, `flash_lite`, `flash`, `pro`), and that in Antigravity's terminal sandbox optional `gh pr view` silently falls back to local git detection (`reflog` → `origin/HEAD` → `nearest-fork`). Keep effort note accurate across hosts.
  - Under `## Provenance`, bump `fcf05456bb` to `57a86aa4a6`.
- `NOTICE` line 11: bump `fcf05456bb` to `57a86aa4a6`.
- `CHANGELOG.md`: under `## [Unreleased]`, add `### Added` (native Antigravity `.antigravity-plugin/plugin.json`, `SKILL.md` `invoke_subagent` support & `Model` tier validation, README docs, manifest/validation tests) and `### Fixed` (`USER_PROMPT_BACKUP` upstream syntax parity; verified upstream Codex parity at `57a86aa4a6`).

- [ ] **Step 4: Run full test suite and strict plugin validation**

Run:
```bash
python3 -m unittest discover -s tests -v
agy plugin validate . --strict
git diff master -- skills/codex-base-review/references/rubric.md
```
Expected:
- All unittests PASS.
- `agy plugin validate . --strict` prints `✔ Validation passed` with exit code 0.
- `git diff master -- skills/codex-base-review/references/rubric.md` produces empty output.

- [ ] **Step 5: Commit**

```bash
git add README.md NOTICE CHANGELOG.md tests/test_plugin.py
git commit -m "Document Antigravity support and refresh Codex provenance SHA"
```
