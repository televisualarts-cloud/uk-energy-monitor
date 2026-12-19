#!/usr/bin/env bash
# publish.sh — publish the current main to the public repo (remote "public") as ONE new
# commit on top of the last public one. The private history (including every MIT-era
# version) never leaves this machine: the public branch only ever holds snapshots.
#
#   bash publish.sh "Short description of what changed"
#   bash publish.sh "Short description" v1.2.3     # ...and tag it as release v1.2.3
#
# Copyright (c) 2026 Andy Smith, G7IZU. Same licence as grid_server.py (PolyForm Strict 1.0.0).
set -euo pipefail
cd "$(dirname "$0")"

[ "$(git rev-parse --abbrev-ref HEAD)" = "main" ] || { echo "Switch to main first."; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "Commit your changes first (git status shows uncommitted files)."; exit 1; }
git remote get-url public >/dev/null 2>&1 || { echo "No 'public' remote."; exit 1; }
python check_builds.py --quiet

msg="${1:-Update $(date -u +%Y-%m-%d)}"
tag="${2:-}"
if [ -n "$tag" ]; then
    [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Version must look like v1.2.3."; exit 1; }
    ! git rev-parse -q --verify "refs/tags/$tag" >/dev/null || { echo "Tag $tag already exists."; exit 1; }
fi
tree=$(git rev-parse "main^{tree}")
parent=$(git rev-parse -q --verify public-main) || { echo "No public-main branch."; exit 1; }
if [ "$(git rev-parse "public-main^{tree}")" = "$tree" ]; then
    [ -n "$tag" ] || { echo "Nothing new to publish."; exit 0; }
    echo "No file changes; tagging the current public commit as $tag."
    git tag -a "$tag" -m "$tag" public-main
    git push public "refs/tags/$tag"
    exit 0
fi
commit=$(git commit-tree "$tree" -p "$parent" -m "$msg")
git update-ref refs/heads/public-main "$commit" "$parent"
git push public public-main:main
if [ -n "$tag" ]; then
    git tag -a "$tag" -m "$tag" "$commit"
    git push public "refs/tags/$tag"
fi
echo "Published $(git rev-parse --short "$commit")${tag:+ as $tag}."
