#!/usr/bin/env bash
# Succeeds only for a commit that may carry a release tag: a merge made on main. A commit of develop is an ancestor
# of main too after the merge, so asking whether main contains it is not enough.
#
#   scripts/release_commit.sh HEAD origin/main
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
sha="$(git rev-parse --verify "${1:?usage: scripts/release_commit.sh COMMIT MAIN}^{commit}")"
if ! git rev-list --first-parent --merges "${2:?usage: scripts/release_commit.sh COMMIT MAIN}" | grep -xF "$sha" > /dev/null; then
  echo "$sha is not a release merge on $2" >&2
  exit 1
fi
