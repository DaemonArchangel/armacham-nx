#!/usr/bin/env bash
# Fetch the exact upstream host code generator; no game data required.
set -euo pipefail
dest="${1:?destination required}"
if [[ -e "$dest" ]]; then
  echo "Refusing existing destination: $dest" >&2
  exit 1
fi
mkdir -p "$dest"
dest="$(cd "$dest" && pwd)"
archive="$dest/rexglue.zip"
curl --fail --location --retry 3 --output "$archive" \
  https://github.com/rexglue/rexglue-sdk/releases/download/v0.10.0/rexglue-sdk-0.10.0-linux-amd64.zip
printf '%s  %s\n' 0388edb3f8fb1444f1b0ad5d440cb02d9690ac20a76b04fd6b7dcc19f59328a6 "$archive" | sha256sum -c - >&2
unzip -q "$archive" -d "$dest/sdk"
mapfile -t binaries < <(find "$dest/sdk" -type f -name rexglue)
if [[ "${#binaries[@]}" != 1 ]]; then
  echo "Expected exactly one rexglue executable" >&2
  exit 1
fi
cli="${binaries[0]}"
chmod +x "$cli"
version="$("$cli" --version 2>&1)"
printf '%s\n' "$version" >&2
grep -Eq '(^|[^0-9])0\.10\.0([^0-9]|$)' <<< "$version"
printf '%s\n' "$cli"
