# Safety and limitations

Use trusted local repositories, trusted snapshots and a private destination. RunStow calls the Git on your PATH. Git reads its own configuration and ignore rules. The tool never needs a remote token. There is no embedded network client, telemetry, automatic cleanup or background monitor.

## What gets saved

The scanner compares filesystem entries with the index and asks Git for ignore decisions. It does not open candidate contents during an audit. The optional path list and error output can reveal sensitive names. Use `audit --json` for an aggregate summary. An inventory contains absolute paths, relative names, branch details and file-version identifiers. Plans and manifests also reveal names. Keep those files outside public repositories and issue reports.

Only selected regular files are copied. The scanner flags likely credentials, active databases, transient files, symlinks, unusual names, device boundaries, submodules and nested repositories for manual handling. A skipped directory may cover many files. Names are an imperfect signal. Check the selection yourself. Inspect caches with `--include-cache`. Use database-native export tools for live data.

## Integrity and recovery

- Pause writers and agents. The scan is a point-in-time observation rather than an atomic filesystem snapshot. Content can change after a check.
- The copy is plaintext. The tool asks for private file and directory permissions. Filesystems can apply different rules. Use a private disk with enough free space. Keep a second copy on independent storage if losing the device matters.
- The tool re-reads the copied files and checks their size and SHA-256. A manifest digest helps detect damage. It cannot authenticate the author or prevent coordinated modification of both files and manifest.
- Refused or failed copies can leave a partial directory. A `.runstow-in-progress` marker means verification did not complete. Keep the originals and start over in a new directory. Avoid modifying the partial folder.
- A snapshot contains paths and bytes. It omits tracked edits, Git history, empty directories, permissions, timestamps, extended attributes, sparse layout and ACLs. Restoring creates a fresh directory without replacing existing files. Verify important files with their original application before deleting any source.

## Scope and limits

Local macOS and Linux filesystems are the target. Windows, remote mounts, concurrent modifications by an adversary and cloud placeholders are outside the tested scope. Scans cap review items at 80,000. Deep paths and unusual names may require manual handling. A green check is limited to this artifact set. No result makes a worktree safe to remove.

## Reporting

For a sensitive issue, use GitHub's private vulnerability reporting option if available. Otherwise open a minimal public issue requesting a private contact channel, without posting sensitive details or files. Share only synthetic fixtures for ordinary bug reports.
