# RunStow

[![CI](https://github.com/Stooooooop/runstow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Stooooooop/runstow/actions/workflows/ci.yml) · [v1.0.0](https://github.com/Stooooooop/runstow/releases/tag/v1.0.0) · [Skill ZIP](https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow-skill-1.0.0.zip) · [Plugin ZIP](https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow-plugin-1.0.0.zip)

**Keep the work your Git worktree is about to lose.** A training run can finish with a clean `git status` and a single copy of `runs/best.ckpt`. RunStow finds ignored and untracked files, copies the ones you pick, and verifies that you can restore them without the original checkout.

[**Try the live demo**](https://stooooooop.github.io/runstow/?lang=en) · [简体中文](README.zh-CN.md) · [CLI](#try-it) · [Codex & Claude Code](#agent-skills) · [Reproduce the loss](docs/replay.md) · [MIT](LICENSE)

[![A clean Git worktree hides a 50 MiB checkpoint. RunStow restores all three selected files after the worktree is removed.](docs/replay.svg)](https://stooooooop.github.io/runstow/?lang=en)

RunStow runs locally on **macOS and Linux** with Git and Python 3.9+. No runtime dependencies, accounts or model keys. It never runs cleanup commands on your checkout. Run it **before** cleanup, while the files still exist.

## Try it

With [uv](https://docs.astral.sh/uv/), try a real snapshot and restore in a disposable Git worktree.

```sh
uvx --from git+https://github.com/Stooooooop/runstow@v1.0.0 runstow demo
```

Or use Python directly. You can also download just [runstow.py](https://github.com/Stooooooop/runstow/releases/latest/download/runstow.py).

```sh
git clone https://github.com/Stooooooop/runstow.git
cd runstow
python3 -IB runstow.py demo
```

The demo restores six synthetic files, leaves three items for review and skips one cache file. To use the shorter command in the examples below, run `pipx install .` from the clone or install it in a virtual environment with `python3 -m pip install .`. Otherwise substitute `python3 -IB /path/to/runstow.py` for `runstow`.

## Before cleaning up a worktree

Run these from the checkout you want to inspect. A subdirectory also works. Start with counts, then inspect relative paths locally.

```sh
runstow audit
runstow audit --paths
runstow audit --paths --include-cache
```

Pause writers. Pick an existing private parent outside all Git repositories. Choose **fresh** output names. Replace the example file paths with your own.

```sh
runstow pack . "$HOME/run-42" --file runs/best.ckpt --file runs/metrics.json
runstow verify "$HOME/run-42"
runstow check . --against "$HOME/run-42"
```

`check` returns **3** when local items still need review. Exit **0** only covers this scan's scope. Inspect your tracked changes, skipped entries, caches, branches and other local state separately. Nothing here approves removal.

Restore to a new directory, even on a machine without the original repository.

```sh
runstow restore "$HOME/run-42" "$HOME/recovered-42"
```

| What you find | What RunStow does |
| --- | --- |
| Checkpoints, tables, outputs, local notes | Suggests them for `pack --recommended`. Review the list first. |
| Files with unfamiliar names | Allows explicit selection with repeated `--file` or a plan. |
| Dependencies and build caches | Counts them separately. Use `--include-cache` to review. |
| Likely credentials, live databases, links, nested repos | Flags them for separate handling and excludes them from copying. |

## Agent skills

The [standalone skill](skills/runstow/SKILL.md) includes the same Python script. No global CLI install or background hook is required. It starts with `audit --json`, which returns counts and bytes without names or paths. It only makes a copy when asked.

**Codex** · Copy the skill from the cloned repository. The last command leaves any existing installation untouched.

```sh
mkdir -p "$HOME/.agents/skills"
test -e "$HOME/.agents/skills/runstow" || cp -R skills/runstow "$HOME/.agents/skills/"
```

Start a fresh session in your project and try `$runstow Review this worktree before cleanup. Report counts only.`

**Claude Code** · Run these inside Claude Code, then start a fresh session.

```text
/plugin marketplace add Stooooooop/runstow
/plugin install runstow@runstow-tools
```

Try `/runstow:runstow Check this worktree without copying anything.` To test a local clone, use `claude --plugin-dir /path/to/runstow`. The repository also includes a [portable plugin manifest](plugin.json).

## Visual review

[Open the sample worktree](https://stooooooop.github.io/runstow/?lang=en) or [download the offline viewer](https://github.com/Stooooooop/runstow/releases/latest/download/RunStow.html). The viewer reads a local inventory and exports a **selection plan**. File copying stays in the CLI or the optional Mac app.

```sh
runstow scan . --out "$HOME/run-42-inventory.json"
# Open that JSON in the viewer, review the selection and export a plan.
runstow pack . "$HOME/run-42-visual" --plan "$HOME/Downloads/runstow-plan.json"
```

For the native Mac app, use `./build.command` in a clone on macOS 13+ with Xcode Command Line Tools. The build signs the app locally. You can use the [source releases](https://github.com/Stooooooop/runstow/releases) without installing an unverified binary.

## Know the limits

- RunStow preserves regular file contents and relative paths. Original permissions, extended attributes, tracked edits, empty directories and Git history are outside its scope.
- Copies are **unencrypted**. Filename heuristics can miss secrets. Keep plans, inventories and snapshots private. For sensitive projects use the downloaded viewer offline.
- A stale plan, a changed file or a failed verification stops the operation. Keep the originals if you see `.runstow-in-progress`. SHA-256 helps detect corruption. Trust the source of your snapshots.
- Read [safety & limitations](SECURITY.md), [development notes](CONTRIBUTING.md) and the [reproducible drill](docs/replay.md).

If RunStow caught something important, a star helps other developers find it. If it missed a file type, [share a synthetic example](https://github.com/Stooooooop/runstow/issues/new/choose).

Also from this account · [MacQueue](https://github.com/Stooooooop/gh-macqueue) helps diagnose macOS jobs stuck in GitHub Actions.
