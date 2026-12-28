#!/usr/bin/env bash
set -euo pipefail
#MISE description="Commit the version bump on the drafted commit, move main to it, and merge it into develop (release workflow only)"
#MISE hide=true

# Usage: bump.sh <version> <sha>     <sha> is the develop commit the draft was made from

VERSION="$1"
SHA="$2"
cd "$(git rev-parse --show-toplevel)"

if ! git merge-base --is-ancestor "$SHA" develop; then
  echo "::error::develop no longer contains the drafted commit. Re-run the workflow to redraft."
  exit 1
fi
if ! git merge-base --is-ancestor origin/main "$SHA"; then
  echo "::error::main has commits that the drafted commit lacks."
  exit 1
fi

git checkout -B main "$SHA"

python3 scripts/release/bump_versions.py "$VERSION"
(cd backend && uv lock)

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add frontend/package.json icon/package.json backend/pyproject.toml backend/kayman/main.py backend/uv.lock
git commit -m "🔖 release: $VERSION"

# develop needs the release commit in its history to find the new tag.
git checkout develop
git merge -m "🔀 [Merge] Release $VERSION into develop" main
