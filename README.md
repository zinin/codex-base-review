# codex-base-review

Claude Code / Antigravity (`agy`) / Grok / Codex plugin: Codex `/review` → "Review against a base branch (PR Style)".

The orchestrator does not review. It resolves the merge-base, then spawns a child with Codex's
review rubric and user prompt — both taken verbatim from the Codex CLI sources, see
[Provenance](#provenance). The child inspects `git diff <merge-base>` and returns JSON findings.

## Install

```
/plugin marketplace add zinin/agent-plugins
/plugin install codex-base-review@zinin
```

In Antigravity (`agy` CLI and App):

```bash
agy plugin install https://github.com/zinin/codex-base-review
# or from a local checkout:
agy plugin install /path/to/codex-base-review
```

Plugins installed via `agy` sync automatically into Antigravity App (`Customizations > Installed`); you can also place the plugin directory directly under `~/.gemini/config/plugins/codex-base-review` (global) or `.agents/plugins/codex-base-review` (workspace). Upgrade with `agy plugin uninstall codex-base-review` followed by the same `agy plugin install`.

In Grok, add the same marketplace, then:

```
grok plugin install codex-base-review --trust
```

In Codex: `codex plugin marketplace add zinin/agent-plugins`, then `codex plugin add codex-base-review@zinin`; run it as `$codex-base-review:codex-base-review master` (the smoke, `codex exec` 0.157, reviewed a branch against master this way).

If you previously copied the skill into `~/.agents/skills/codex-base-review` (or the `~/.claude/skills` / `~/.grok/skills` symlinks), remove that copy after installing the plugin so only one `codex-base-review` is loaded.

## Usage

```
/codex-base-review
/codex-base-review glm-5-3
/codex-base-review grok-4.6 main
```

Plugin-qualified name, if the bare command is taken: `/codex-base-review:codex-base-review` (Claude Code, Antigravity, Grok).

| Tokens | Meaning |
|---|---|
| none | inherit session model; auto-detect base |
| one git ref | base branch; inherit model |
| one non-ref token | model; auto-detect base |
| two tokens | `model` then `base-branch` |

On Antigravity (`agy`), `invoke_subagent` accepts only the model tiers `inherit`, `flash_lite`, `flash`, and `pro`; omit the model argument to inherit the session model, and any other non-ref token stops immediately with an error (catching both unsupported slugs and misspelled branch names).

Auto-detect order: GitHub PR base → reflog "cut from" → `origin/HEAD` → nearest local fork.
Same-name tracking refs (`origin/<current-branch>`) are skipped. In Antigravity's default terminal sandbox, `merge_base.py` stays sandboxed, so optional `gh pr view` silently falls back to local git detection (`reflog` → `origin/HEAD` → `nearest-fork`). If `git diff <merge-base>`
is empty, the skill stops and does not spawn a reviewer.

Effort is not an argument. The child inherits the session `/effort` (on Grok, clamped to the chosen model's `reasoning_efforts`).

## What it is not

- Uncommitted-only review, single-commit review, or posting a GitHub review.
- Grok's bundled `/review` — different rubric and output.

## Provenance

The prompt is not original work. It is lifted from the OpenAI Codex CLI
([openai/codex](https://github.com/openai/codex), Apache-2.0), so that a review here returns
what Codex's own `/review` would return:

| This repo | Codex CLI source |
|---|---|
| `skills/codex-base-review/references/rubric.md` | `codex-rs/prompts/templates/review/rubric.md` — byte-identical copy |
| `USER_PROMPT` / `USER_PROMPT_BACKUP` in `scripts/merge_base.py` | `BASE_BRANCH_PROMPT` / `BASE_BRANCH_PROMPT_BACKUP` in `codex-rs/prompts/src/review_request.rs` |
| `merge_base_with_head()` in `scripts/merge_base.py` | `merge_base_with_head()` in `codex-rs/git-utils/src/branch.rs` — prefer the upstream ref when it is ahead of the local branch |

Checked against Codex CLI at commit `57a86aa4a6`. Do not paraphrase or "improve" the rubric:
the whole point is to keep Codex's wording, its priority tags (`[P0]`…`[P3]`) and its JSON
output schema.

Not from Codex: base-branch auto-detection. The Codex TUI asks which branch to compare
against; this plugin guesses, and stops instead of guessing when the resulting diff is empty.

The plugin's own code is MIT (`LICENSE`); the vendored rubric remains under Codex's
Apache-2.0 license. `NOTICE` lists exactly what was taken and what was changed;
`third_party/codex/LICENSE` carries the Apache-2.0 text.

This is an unofficial plugin: not affiliated with, endorsed by, or sponsored by OpenAI.
"Codex" is used only to describe the review it reproduces.

## Dependencies

- `git`
- `python3` (stdlib only; `scripts/merge_base.py`)
- `gh` optional, used only to read an open PR's base (3s timeout)
