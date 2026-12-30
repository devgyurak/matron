#!/usr/bin/env bash
# Prints the head of the release notes: the supported Blood version and how to depend on this release.
# Fails when the tag does not match package.blood or a README. .github/workflows/release.yml runs it for every tag.
#
#   scripts/release_notes.sh v0.0.1
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
tag="${1:?usage: scripts/release_notes.sh vX.Y.Z}"
version="$(sed -nE 's/^[[:space:]]*version:[[:space:]]*"([0-9.]+)".*/\1/p' package.blood)"
blood="$(sed -nE 's/^[[:space:]]*toolchain:[[:space:]]*"([0-9.]+)".*/\1/p' workspace.blood)"
[ -n "$blood" ] || { echo "workspace.blood pins no toolchain" >&2; exit 1; }
[ "$tag" = "v$version" ] || { echo "The tag is $tag, but package.blood says $version" >&2; exit 1; }
for readme in README.md README.ko.md; do
  for text in "tag: \"$tag\"" "toolchain: \"$blood\"" "--branch $tag"; do
    # Every mention counts: one that is right must not hide another that is stale.
    found="$(grep -oE -- "${text%% *} [^ ]+" "$readme" | sort -u || true)"
    [ "$found" = "$text" ] || { echo "$readme must say only '$text', but says: ${found:-nothing}" >&2; exit 1; }
  done
done

cat <<NOTES
**Supported Blood version: $blood.** This release was built and tested with it. Other versions may not compile, so pin it in your app:

\`\`\`text
toolchain: "$blood"
source: .Git { url: "https://github.com/devgyurak/matron.git", tag: "$tag" }
\`\`\`

[Use it in your app](https://github.com/devgyurak/matron/blob/$tag/README.md#use-it-in-your-app) has the whole file.
NOTES
