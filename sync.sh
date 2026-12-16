#!/usr/bin/env bash
set -euo pipefail

if (( $# )); then
    printf 'Usage: bash sync.sh\n' >&2
    exit 2
fi
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
origin=$(git config --local --get remote.origin.url) || {
    printf 'No origin remote. Clone https://github.com/lmansf/ring-vault-demo.git first.\n' >&2
    exit 1
}
case "$origin" in
    https://github.com/lmansf/ring-vault-demo.git|https://github.com/lmansf/ring-vault-demo|git@github.com:lmansf/ring-vault-demo.git) ;;
    *) printf 'Unexpected GitHub origin; no files were changed.\n' >&2; exit 1 ;;
esac
if [[ "$(git symbolic-ref --quiet --short HEAD || true)" != main ]]; then
    printf 'Switch to main before syncing. No files were changed.\n' >&2
    exit 1
fi
if [[ -n "$(git status --porcelain --untracked-files=normal)" ]]; then
    printf 'Local changes found. Commit or move them before syncing. No files were changed.\n' >&2
    exit 1
fi
git fetch --no-tags origin refs/heads/main
if ! git merge-base --is-ancestor HEAD FETCH_HEAD; then
    printf 'Local main has commits not on GitHub. Refusing to overwrite or rebase them.\n' >&2
    exit 1
fi
git merge --ff-only FETCH_HEAD
printf 'Ring Vault is synced to %s\n' "$(git rev-parse --short HEAD)"
