# What can disappear from a clean Git worktree?

[Try the interactive Git quiz](https://stooooooop.github.io/runstow/drill/?lang=en) · [查看中文实验](https://stooooooop.github.io/runstow/drill/?lang=zh)

A developer [reported losing trained models during cleanup](https://github.com/anthropics/claude-code/issues/117682). Another [reported missing untracked files with a Git status setting](https://github.com/openai/codex/issues/66097). These are user reports. The test below uses Git alone and makes no claim about current versions of either agent.

## Reproduce in isolation

From a clone, run `python3 -B tests/replay.py`. It creates two linked worktrees inside a fresh temporary directory. The test calls `git worktree remove` **only inside that fixture**. It needs roughly 160 MiB of free space. Never point a manual reproduction at a real worktree.

Each tree contains a synthetic 50 MiB checkpoint, a 15-byte metrics file, a 15-byte note, and a disposable JS cache. Git ignores all four. No model is downloaded. The script captures the original SHA-256 values before either run.

| Observation | Plain Git | With RunStow |
| --- | --- | --- |
| Output from `git status --porcelain` | Empty | Empty |
| Worktree after ordinary removal | Absent | Absent |
| Selected bytes saved outside the worktree | 0 | 52,428,830 |
| Files restored from that copy | No copy | 3 of 3 |
| Cache files in the copy | No copy | 0 |

The [browser replay](drill/index.html) displays a recording of this experiment. To compare it with a fresh run, use `python3 -B tests/replay.py --web | diff -u docs/drill/observed.js -`. The CI workflow repeats the comparison. The recorded data omits timings and host information.

The assertions check the removed directory and the restored file digests. The original worktree is gone before the recovery step. The times in the JSON output depend on storage and filesystem caches. Treat this as a functional test.

## What this adds to Git

- `git status --ignored` can reveal ignored directories. RunStow inventories individual files and suggests which to copy.
- `git stash --all` can capture ignored files and changes the contents of the worktree. RunStow writes chosen files to an independent directory and leaves originals in place.
- If you already back up whole worktrees, keep doing that. RunStow is useful when you want a small, inspectable subset before cleanup.

The separate `runstow demo` command is an interactive introduction with six suggested files and three items left for review. It uses a smaller fixture and does not issue a worktree removal command.
