#!/usr/bin/env python3
"""Prepare a fresh pinned Mesa checkout for the documented Linux/Docker build."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BASE = "d4a00ea0ab3f59afb967cc5d779e4263d237bd77"
BASE_IMAGE = "devkitpro/devkita64@sha256:1fc388c3a0d34bd2045a6dadcb1020e069d5f876a187fd705de14b4440c00282"

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected upstream build recipe: {old}")
    return text.replace(old, new)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=ROOT/"third_party/mesa-switch")
    args = parser.parse_args()
    dest = args.dest.resolve()
    if dest.exists():
        raise SystemExit(f"Refusing existing checkout: {dest}")
    patches = sorted((ROOT/"patches/mesa-switch").glob("000*.patch"))
    if [p.name[:4] for p in patches] != [f"{i:04d}" for i in range(1, 9)]:
        raise SystemExit("Expected exactly the eight documented Mesa patches")
    dest.mkdir(parents=True)
    def git(*params):
        return subprocess.check_output(["git", "-C", str(dest), *params], text=True).strip()
    git("init")
    git("remote", "add", "origin", "https://github.com/danfromtico/mesa-switch.git")
    git("fetch", "--depth=1", "--no-tags", "origin", BASE)
    git("checkout", "--detach", "FETCH_HEAD")
    if git("rev-parse", "HEAD") != BASE:
        raise SystemExit("Unexpected Mesa revision")
    for patch in patches:
        git("apply", "--check", "--index", str(patch))
        git("apply", "--index", str(patch))
    patched_tree = git("write-tree")
    dockerfile = dest/"Docker.rust"
    text = dockerfile.read_text()
    text = replace_once(text, "FROM devkitpro/devkita64:latest", "FROM " + BASE_IMAGE)
    text = replace_once(text, "make -j$(nproc)", "make -j3")
    text = replace_once(text, "rustup component add rust-src",
                        "rustup component add rust-src && rustup target add aarch64-unknown-linux-gnu")
    dockerfile.write_text(text)
    build = dest/"build-switch-p8.sh"
    text = build.read_text()
    text = replace_once(text, "ninja -C /project/builddir-native", "ninja -j3 -C /project/builddir-native")
    text = replace_once(text, "ninja -C /project/builddir-switch", "ninja -j3 -C /project/builddir-switch")
    text = replace_once(text, "docker exec -e MESA_SWITCH_RUST_TARGET=",
                        "docker exec -e CARGO_BUILD_JOBS=3 -e MESA_SWITCH_RUST_TARGET=")
    build.write_text(text)
    provenance = {
        "mesa_commit": BASE, "patched_tree": patched_tree, "base_image": BASE_IMAGE,
        "patches": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in patches},
        "dockerfile_sha256": hashlib.sha256(dockerfile.read_bytes()).hexdigest(),
        "build_recipe_sha256": hashlib.sha256(build.read_bytes()).hexdigest(),
    }
    (dest/"armacham-provenance.json").write_text(json.dumps(provenance, indent=2)+"\n")
    print(json.dumps(provenance, indent=2))

if __name__ == "__main__":
    main()
