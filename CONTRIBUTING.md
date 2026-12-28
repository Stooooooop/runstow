# Contributing to RunStow

A useful first contribution is a small, reproducible example of a **missed artifact**. Start from a temporary Git repository and make the file contents synthetic. Include the relative path, ignore rule, expected treatment, OS and Git version. Do not attach real inventories, keys, model weights or private project names.

## Run the checks

Use Python 3.9+, a recent Git and Node.js 18+. The CLI and tests have no runtime packages to install. From the project root run

```sh
python3 -B build.py
python3 -B -m unittest discover -s tests -v
node --test tests/ui.test.mjs tests/drill.test.mjs
python3 -B tests/replay.py --web | diff -u docs/drill/observed.js -
git diff --exit-code -- docs/index.html skills/runstow/scripts/runstow.py
```

The final command checks that generated files match the index. Stage intended changes before running it. The recovery drill removes its own temporary worktrees. The CLI never does that to a user's checkout.

- Edit `runstow.py` for classification and snapshot behavior. Add a regression test that shows the change. Keep the standard library as the only Python runtime dependency.
- Edit `ui/` for the bilingual viewer. The offline build must work without a network connection. Avoid rendering file names as HTML.
- Run `python3 -B build.py` to refresh the standalone skill script, the Pages viewer and a local copy of RunStow.html. Commit changes to the first two generated files.
- Keep the demo synthetic. Avoid blanket rules that treat all files under a build directory as disposable.
- For Claude Code changes, validate the local directory with `claude plugin validate --strict .`. On a Mac, use `./build.command` to compile the optional Swift app.

Small pull requests with a test, a brief explanation and both languages updated when relevant are welcome.

## Release packages

With a current Python and pip, run `python3 -B build.py` and then `python3 -B release.py /path/to/new-directory`. This creates the standalone script, offline viewer, skill and plugin ZIPs, Python wheel and checksums. Publishing a GitHub Release with a tag matching the plugin version runs the same process on the tagged sources. The upload step only attaches files to that existing release.
