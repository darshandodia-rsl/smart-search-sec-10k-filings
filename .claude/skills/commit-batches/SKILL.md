---
name: commit-batches
description: Split the uncommitted changes in the smart-search-sec-10k-filings project into logical batches, stage one batch at a time and give a one-line commit message for each; the user commits, then says "next". Never commits or pushes. Use only when the user invokes /commit-batches.
disable-model-invocation: true
argument-hint: "[optional hint, e.g. 'PLAN.md last']"
---

# Commit batches

The user commits by hand (project rule: one commit per completed step, only when the user says).
This skill only **stages** and **proposes messages**. Never run `git commit` or `git push`.

## 1. Survey
- Run `git status --short` and `git diff HEAD --stat`. Untracked files do not show in the diff,
  so list them from the status output.
- Skim the diffs (and the last rows of `PROGRESS_LOG.md`) enough to know which changes belong together.
  Ignore secrets and git-ignored files (`.env`, `data/`); warn if one is about to be staged.
- Run `git reset -q` first if the index already holds a partial or mixed selection, so every
  batch is staged from scratch.

## 2. Plan the batches
Group by purpose, not by folder: one feature or fix = code + the config/dependency files it
needs. Put `PLAN.md`, `PROGRESS_LOG.md` (and other docs) in a **last** batch. Say the full plan in a short list
(batch number, files, one-line purpose) before staging the first batch. If a single file mixes
two purposes, say so and keep it in the batch where most of it belongs (no `git add -p`;
interactive flags are not supported).

## 3. Stage one batch, then stop
- `git add <explicit paths>` (never `git add -A` / `.`), then `git status --short` to confirm.
- Reply with: what is staged (one line) and the commit message in a code block.
- Message: **one line**, plain, imperative or past tense matching the repo's recent history
  (`git log --oneline -5`). No trailing attribution unless the user asks.
- End by telling the user to say "next" after committing. **Stop and wait.**

## 4. On "next"
Stage the next batch the same way. Before staging, run `git status --short` to check the
previous batch was really committed (staged files gone). If it still shows staged, say so
instead of moving on. After the last batch, say nothing else is left.
