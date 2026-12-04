#!/usr/bin/env python3
"""Prepare a fresh, verified ReXGlue checkout; never reset an existing checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "patches/native-vulkan"

def git(dest, *args):
    return subprocess.check_output(["git", "-C", str(dest), *args], text=True).strip()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=ROOT/"third_party/rexglue-sdk")
    parser.add_argument("--no-submodules", action="store_true",
                        help="Verify patches only; not a build-ready SDK")
    opts = parser.parse_args()
    dest = opts.dest.resolve()
    manifests = [json.loads((PATCHES / name).read_text()) for name in
                 ("manifest.json", "gamma-present.json", "input-release.json")]
    for m in manifests:
        if hashlib.sha256((PATCHES/m["patch"]).read_bytes()).hexdigest() != m["sha256"]:
            raise SystemExit("Patch checksum mismatch: " + m["patch"])
    if dest.exists():
        raise SystemExit("Refusing existing destination: " + str(dest))
    dest.mkdir(parents=True)
    base = manifests[0]
    git(dest, "init")
    git(dest, "remote", "add", "origin", base["origin"])
    git(dest, "fetch", "--depth=1", "--no-tags", "origin", base["base_commit"])
    git(dest, "checkout", "--detach", "FETCH_HEAD")
    if git(dest, "rev-parse", "HEAD") != base["base_commit"]:
        raise SystemExit("Wrong base commit")
    for m in manifests:
        patch = str(PATCHES/m["patch"])
        git(dest, "apply", "--check", "--index", patch)
        git(dest, "apply", "--index", patch)
        if "patched_tree" in m and git(dest, "write-tree") != m["patched_tree"]:
            raise SystemExit("Patched tree mismatch: " + m["patch"])
    if not opts.no_submodules:
        git(dest, "submodule", "update", "--init", "--recursive")
        actual = git(dest, "submodule", "status", "--recursive").splitlines()
        expected = base["recursive_submodules"]
        def entries(lines):
            result = set()
            for line in lines:
                if line.startswith(("-", "+", "U")):
                    raise SystemExit("Uninitialized or mismatched submodule: " + line)
                sha, path, *_ = line.split()
                result.add((sha, path))
            return result
        if entries(actual) != entries(expected):
            raise SystemExit("Submodule set differs from manifest")
    print("Verified SDK patch stack:", dest)
    if opts.no_submodules:
        print("Patch-only validation; SDK not ready for compilation.")

if __name__ == "__main__":
    main()
