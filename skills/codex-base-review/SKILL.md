---
name: codex-base-review
description: Use when the user runs /codex-base-review, asks for a Codex-style PR review against a base branch, or wants a merge-base review on a chosen model. Not for uncommitted-only review, single-commit review, or posting a GitHub review.
argument-hint: "[model] [base-branch]"
user-invocable: true
---

# Codex Base-Branch Review

You are the orchestrator. You never review the diff. A child reviewer does, with Codex's rubric and user prompt.

**Core principle:** Same result as Codex `/review` → "Review against a base branch (PR Style)".

## Arguments

Parse up to two tokens from the invocation arguments (`$ARGUMENTS` where expanded, or the text after the slash command in Antigravity, Grok, and Codex).

| Tokens | Meaning |
|---|---|
| none | inherit session model; auto-detect base |
| one token that `git rev-parse --verify` (or `origin/<token>`) resolves | base branch; inherit model |
| one token that does not resolve as a ref | model; auto-detect base |
| two tokens | `model` then `base-branch` |

Pass a model override to the child spawn tool only when the user named one. Do not pass effort: the child inherits the session `/effort` (on Grok, clamped to that model's `reasoning_efforts`, or catalog default if the level is missing).

**Antigravity (`agy`):** `invoke_subagent`'s `Model` accepts only `inherit`, `flash_lite`, `flash`, or `pro`. Omit `Model` (or pass `"inherit"`) when no model was named. If a non-ref token (or the first of two tokens) is not one of those four values, **stop immediately** without calling `invoke_subagent`, list the valid tiers (`inherit`, `flash_lite`, `flash`, `pro`), and note that the token may be a misspelled branch name.

## Setup

`SKILL_DIR` = `${CLAUDE_SKILL_DIR}` when pre-expanded by the harness; otherwise the directory containing this `SKILL.md` resolved from its path in `<skills>`.

1. Confirm git: `git rev-parse --is-inside-work-tree`. If this fails, stop.
2. Run the helper with literal absolute paths (no shell variables or `$(...)`, so prefix-matching approval rules apply):

```text
python3 <SKILL_DIR>/scripts/merge_base.py
python3 <SKILL_DIR>/scripts/merge_base.py --branch <base-branch>
```

Use `--branch` only when the user named a base. On Antigravity (`agy`), run `merge_base.py` inside the standard terminal sandbox (do not pass `BypassSandbox: true`): local git works cleanly there, and optional `gh pr view` silently falls back to `reflog` → `origin/HEAD` → `nearest-fork` without network or auth. Read JSON stdout: `base_branch`, `merge_base_sha`, `user_prompt`, `detection`, `empty`. If the helper exits non-zero, print stderr and stop.

If `empty` is true, **do not spawn a reviewer**. Report the base, detection, and SHA, and that `git diff <sha>` has no tracked changes. Do not invent a range from `HEAD^`, the previous merge, or another branch. Suggest passing a base explicitly (often the default remote, `origin/HEAD`). Stop.

3. Read `<SKILL_DIR>/references/rubric.md` in full. That file is the child's system prompt. Do not summarize it, rewrite it, or paste a different rubric.

## Spawn the reviewer

Spawn a **new** child with a clean context:

- **Antigravity (`agy` CLI & App):** call `invoke_subagent` with:
  - `TypeName`: `"self"`
  - `Role`: `"Base-Branch Code Reviewer"`
  - `Model`: the validated user tier (`inherit`, `flash_lite`, `flash`, or `pro`), or omit to inherit the session model and effort
  - `Prompt`: the child prompt below, with `Deliver the raw JSON object to the parent via send_message.` appended to its trailing operational line
  End the turn without polling and wait for the subagent's reply. If the subagent goes idle without sending the JSON payload, send it one `send_message` asking it to return the JSON object.
- **Claude Code (`Task`), Grok (`spawn_subagent`), Codex (`spawn_agent`):**
  - `subagent_type` / agent type: `general-purpose`
  - `description`: `[reviewer] base-branch vs <base_branch>`
  - `model`: user token, or omit

On every host:

- Do **not** pass effort, persona, or capability mode
- Do **not** review inline, even if the diff looks small
- Do **not** invoke `/review` or any other skill

Child prompt, in this order:

```
<verbatim contents of references/rubric.md>

---

<user_prompt from the helper, verbatim>
```

Add one line after the user prompt: `Do not invoke skills or slash commands. Do not modify files.`

## After the child returns

Parse the last assistant message (or subagent reply delivered to the parent) as Codex `ReviewOutputEvent` JSON (`findings`, `overall_correctness`, `overall_explanation`, `overall_confidence_score`). If the whole text is not JSON, take the substring from the first `{` to the last `}`. If that still fails, show the raw text and stop.

Present to the user:

1. Base: `<base_branch>` (`detection`), merge-base SHA
2. Model (child model, or inherited session model) and that effort was inherited from the session
3. Each finding: title, priority, file:lines, body
4. Overall correctness + explanation

Do not fix the code. Do not post a GitHub review.

## Common mistakes

| Excuse | Reality |
|---|---|
| "The diff is tiny, I'll review it here" | Orchestrator never reviews. Always spawn. |
| "`git diff main` is the PR" | That is vs the tip, including later base commits. The helper computes merge-base; the child runs `git diff <sha>`. |
| "Markdown is clearer than JSON" | The child emits the rubric schema. You format after parse. |
| "Missing tests / commit message are findings" | The rubric drops non-blocking nits. Flag only defects the author would fix. |
| "I'll call /review" | Different rubric, different output. This skill replaces that path. |
| "Reflog says Created from origin/<this-branch>" | That is the tracking branch, not the PR base. The helper skips it and tries `origin/HEAD`. |
| "Empty diff, I'll review HEAD^ / the last merge" | Empty means stop. Do not pick a substitute range. |
| "I'll poll the Antigravity subagent in a loop" | `invoke_subagent` notifies the parent when done. End the turn without polling and wait for its reply. |
| "I'll pass the user's slug directly to `agy` `Model`" | `agy` accepts only `inherit`, `flash_lite`, `flash`, or `pro`. Stop on any other non-ref token — it may be an unsupported slug or a misspelled branch. |
