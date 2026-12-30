#!/usr/bin/env bash
# Keeps one open issue while Blood has a newer release than workspace.blood pins. Blood releases almost daily, so a
# newer version renames the open issue. Closing the issue of a version keeps it closed.
#
#   scripts/blood_release.sh --dry-run    # only says what it would do
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
label=blood-release
pinned="$(sed -nE 's/^[[:space:]]*toolchain:[[:space:]]*"([0-9.]+)".*/\1/p' workspace.blood)"
latest="$(gh api repos/anomalyco/blood/releases/latest --jq .tag_name)"
latest="${latest#v}"
for v in "$pinned" "$latest"; do
  [[ "$v" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Not a version: '$v'" >&2; exit 1; }
done
if [ "$(printf '%s\n' "$pinned" "$latest" | sort -V | tail -n 1)" = "$pinned" ]; then
  echo "Up to date: pinned $pinned, latest $latest"
  exit 0
fi

title="Blood $latest is out"
body="Blood [$latest](https://github.com/anomalyco/blood/releases/tag/v$latest) is newer than $pinned, which Matron pins. Read the notes of every version in between.

The skill \`blood-upgrade\` has the steps. An upgrade is a pull request of its own, and apps that use Matron need the same version."

run() { if [ "${dry:-}" ]; then echo "would run: $1 $2 $3"; else "$@"; fi; }
[ "${1:-}" != --dry-run ] || dry=1

issues="$(gh issue list --label "$label" --state all --limit 200 --json number,state,title --jq '.[] | "\(.number)\t\(.state)\t\(.title)"')"
if cut -f3 <<< "$issues" | grep -qxF "$title"; then
  echo "There is already an issue: $title"
  exit 0
fi
open="$(awk -F'\t' '$2 == "OPEN" { print $1; exit }' <<< "$issues")"
echo "$title, Matron pins $pinned"
if [ -n "$open" ]; then
  run gh issue edit "$open" --title "$title" --body "$body"
else
  run gh label create "$label" --force --color c52b30 --description "A newer Blood release"
  run gh issue create --title "$title" --body "$body" --label "$label"
fi
