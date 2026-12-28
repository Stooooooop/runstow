[![RunStow · Save what Git ignores.](docs/assets/runstow-cover.jpg)](https://stooooooop.github.io/runstow/drill/?lang=en)

**Save ignored and untracked files before removing a Git worktree.** A clean `git status` can hide your only checkpoint. RunStow finds local files, copies the ones you select outside the repository and verifies the copy. Everything runs locally.

[**简体中文**](README.zh-CN.md) · [Try the Git quiz](https://stooooooop.github.io/runstow/drill/?lang=en) · [Open the viewer](https://stooooooop.github.io/runstow/?lang=en) · [Releases](https://github.com/Stooooooop/runstow/releases) · [![CI](https://github.com/Stooooooop/runstow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Stooooooop/runstow/actions/workflows/ci.yml)

| I want to… | Start here |
| --- | --- |
| Check my project now | [Download runstow.py][script] and follow [the first two steps](#try-it) |
| Pick files in a browser | [Create an inventory and export a plan](#visual-review) |
| Use an agent | [Codex skill](#codex) · [Claude Code plugin](#claude-code) |
| Install the short command or build the Mac app | [Installation options](#installation-options) |

**Run before cleanup.** RunStow never removes worktrees or stops other tools from doing so. Recovery requires a prior copy. Save tracked changes and Git history separately.

## Try it

**1. Test the tool without touching your project.** On macOS or Linux with Git and Python 3.9+, save [runstow.py][script] to your Downloads folder. Open Terminal. The examples assume the file is named exactly `$HOME/Downloads/runstow.py`. Adjust the path if needed. No clone or package installation is required.

```sh
python3 -IB "$HOME/Downloads/runstow.py" demo
```

Look for **Restored 6 files** and **3 items still need review**. Both are expected. This creates and removes a temporary example. Your own files have not been backed up.

**2. Inspect your own worktree.** Open Terminal **in the project you want to protect**. Confirm the first command shows the right project. The dot means the current directory. Both commands are read-only.

```sh
git rev-parse --show-toplevel
python3 -IB "$HOME/Downloads/runstow.py" audit . --paths
```

Look under `ignored` and `untracked`. Use actual paths relative to the worktree root. Quote paths containing spaces. If names appear as escaped text, use [visual review](#visual-review).

| What the audit shows | What to do |
| --- | --- |
| `weight`, `data`, `result`, `draft` | Review the suggestions. Use individual paths or `--recommended` for the entire suggested set. |
| `other` | Select explicitly. **Zero suggestions can still mean files at risk.** A local marker and a Git bundle can both be here. |
| `cache` | Add `--include-cache` to the audit to see individual paths. |
| Sensitive names, databases, links or skipped directories | Inspect separately. RunStow will not copy them. |

## Back up and restore

**3. Copy selected files.** Pause writers. Stay in the same worktree root. Replace both sample paths with paths from your audit. For a single file, remove the second `--file` and its value. Use a new destination in an existing private folder outside every Git repository. Copies are **unencrypted**.

```sh
python3 -IB "$HOME/Downloads/runstow.py" pack . "$HOME/run-42" --file runs/best.ckpt --file runs/metrics.json
```

For an ignored marker and bundle, the selection might instead be `--file .local-state/task-base --file .local-state/transfer.bundle`. Only pass files that actually exist. A successful copy creates `$HOME/run-42/files/` and `$HOME/run-42/manifest.json`. The originals stay in place.

**4. Verify the snapshot and check for omissions.** Use the same snapshot path throughout. The first command checks the saved bytes. The second compares the current worktree with the saved files.

```sh
python3 -IB "$HOME/Downloads/runstow.py" verify "$HOME/run-42"
python3 -IB "$HOME/Downloads/runstow.py" check . --against "$HOME/run-42"
```

`"pending": []` means no outstanding items in the scanned scope. Exit **3** means review the remaining paths or changed files. A verified copy can still leave other files unprotected. Check tracked edits, skipped folders and caches separately. No result authorizes deletion.

**5. Test a restore before cleanup.** This creates a separate, new directory. Open a restored file in its usual application. To restore later you only need the snapshot folder and the tool.

```sh
python3 -IB "$HOME/Downloads/runstow.py" restore "$HOME/run-42" "$HOME/recovered-42"
```

## Visual review

Use this route **instead of step 3** if you prefer checkboxes. With [runstow.py][script] in Downloads, run the following from your project root.

```sh
python3 -IB "$HOME/Downloads/runstow.py" scan . --out "$HOME/run-42-inventory.json"
```

1. [Open the viewer](https://stooooooop.github.io/runstow/?lang=en) or [download the offline HTML][viewer]. For a private project, use the offline file and the commands here. Its built-in help is from v1.0.0.
2. Choose **Open inventory** and select `run-42-inventory.json` in your home folder. Confirm the example name has changed to your project. Review selections across all filters.
3. Choose **Review plan → Export plan**. The plan contains file names and version identifiers. **No files have been backed up yet.**
4. In the same worktree, run the commands below. Replace the plan path if the browser renamed the file or used a different folder.

```sh
python3 -IB "$HOME/Downloads/runstow.py" pack . "$HOME/run-42-visual" --plan "$HOME/Downloads/runstow-plan.json"
python3 -IB "$HOME/Downloads/runstow.py" verify "$HOME/run-42-visual"
python3 -IB "$HOME/Downloads/runstow.py" check . --against "$HOME/run-42-visual"
```

For a test restore, use step 5 with `"$HOME/run-42-visual"` as the snapshot.

## Agent skills

Both options include the script and [skill instructions](skills/runstow/SKILL.md). Start with an audit. Request a backup separately and specify what to save and where. Neither option installs an automatic cleanup hook.

### Codex

Download the [skill ZIP][skill]. Extract it so the file is at `~/.agents/skills/runstow/SKILL.md`, with `scripts/` next to it. The commands below assume a first install and skip an existing folder. No repository clone is needed.

```sh
mkdir -p "$HOME/.agents/skills"
test -e "$HOME/.agents/skills/runstow" || unzip -n "$HOME/Downloads/runstow-skill-1.0.0.zip" -d "$HOME/.agents/skills"
python3 -IB "$HOME/.agents/skills/runstow/scripts/runstow.py" demo
```

Start a new Codex session in the target project and send this prompt.

```text
$runstow Check this worktree before cleanup. Report counts only. Do not copy or delete anything.
```

### Claude Code

Enter these two commands **one at a time inside Claude Code**.

```text
/plugin marketplace add Stooooooop/runstow
/plugin install runstow@runstow-tools
```

Start a new session and try the following.

```text
/runstow:runstow Check this worktree. Report counts only. Do not copy or delete anything.
```

Alternatively, extract the [plugin ZIP][plugin] and run `claude --plugin-dir /path/to/extracted-folder` from your project. Point it to the folder containing `plugin.json`.

## Installation options

**Short CLI command.** If you already use uv, download the [wheel][wheel] and install it once. If the terminal cannot find `runstow`, check the tool directory printed by uv or continue with the single-script commands above. Running the demo with Python or `uvx` does not install a permanent command.

```sh
uv tool install "$HOME/Downloads/runstow-1.0.0-py3-none-any.whl"
runstow --version
runstow audit . --paths
```

**Mac app.** On macOS 13+ with Xcode Command Line Tools, build from source. Open the resulting locally signed `RunStow.app`. Choose **Open worktree** to leave the synthetic example.

```sh
git clone https://github.com/Stooooooop/runstow.git
cd runstow
./build.command
```

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| `can't open file` or `not a git repository` | Check the download name and location. Open Terminal in the worktree you want to inspect. |
| `Missing or invalid requested file` | Replace the sample names. Use exact paths relative to the worktree root, even from a subdirectory. |
| Output exists or is inside Git | Choose a fresh name in a private location outside all repos. Do not overwrite an earlier copy. |
| Plan rejected or inventory changed | Stop writers, scan to a **new** inventory file, review it and export a **fresh** plan. |
| `.runstow-in-progress` appears | The copy is incomplete. Keep your originals and retry in a new folder. |

RunStow preserves file bytes and relative paths. It omits timestamps, original permissions, extended attributes and empty directories. Filename rules can miss secrets. Keep inventories, plans and snapshots private. Only restore snapshots you trust. See [safety and limits](SECURITY.md), [the reproducible experiment](docs/replay.md), [contributing](CONTRIBUTING.md) and [MIT license](LICENSE).

If it helped you keep an important file, a star helps others discover RunStow. [Report a missed file type with synthetic data](https://github.com/Stooooooop/runstow/issues/new/choose).

Also from this account · [MacQueue](https://github.com/Stooooooop/gh-macqueue) helps diagnose macOS jobs stuck in GitHub Actions.

[script]: https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow.py
[viewer]: https://github.com/Stooooooop/runstow/releases/download/v1.0.0/RunStow.html
[skill]: https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow-skill-1.0.0.zip
[plugin]: https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow-plugin-1.0.0.zip
[wheel]: https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow-1.0.0-py3-none-any.whl
