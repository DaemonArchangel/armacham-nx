#!/usr/bin/env python3
"""Annotate SDK profiler image-relative PCs/LRs/stacks using the matching ELF."""
import argparse
import bisect
import re
import subprocess
from pathlib import Path

OFFSET = re.compile(r"imagen\+0x([0-9a-fA-F]+)")
GUEST = re.compile(r"^(?:__imp__)?sub_([0-9a-fA-F]{8})(?:[.$].*)?$")

class Symbols:
    def __init__(self, listing):
        self.base = None
        entries = []
        for line in listing.splitlines():
            fields = line.split(maxsplit=3)
            if len(fields) == 4:
                address, size, kind, name = fields
            elif len(fields) == 3:
                address, kind, name = fields
                size = "0"
            else:
                continue
            try:
                address, size = int(address, 16), int(size, 16)
            except ValueError:
                continue
            if name == "_start":
                self.base = address
            if kind in ("T", "t", "W", "w") and size:
                entries.append((address, size, name))
        if self.base is None:
            raise ValueError("matching ELF symbol table must contain _start")
        # Prefer translated implementation names to equal-address aliases;
        # do not attribute padding or unsized symbols to a guessed function.
        entries.sort(key=lambda x: (x[0], x[1], bool(GUEST.fullmatch(x[2])),
                                    x[2].startswith("__imp__"), x[2]))
        self.entries = entries
        self.starts = [x[0] for x in entries]
        self.max_size = max((x[1] for x in entries), default=0)

    def lookup(self, offset):
        address = self.base + offset
        idx = bisect.bisect_right(self.starts, address) - 1
        while idx >= 0:
            start, size, name = self.entries[idx]
            if address - start >= self.max_size:
                break
            if start <= address < start + size:
                return name, address - start
            idx -= 1
        return None

    def annotate(self, text):
        def resolve(match):
            hit = self.lookup(int(match.group(1), 16))
            if not hit:
                return match.group(0) + " [unresolved]"
            name, delta = hit
            guest = GUEST.fullmatch(name)
            label = name + f"+0x{delta:x}"
            if guest:
                label += f"; PPC function 0x{guest.group(1).upper()}"
            return match.group(0) + " [" + label + "]"
        return OFFSET.sub(resolve, text)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("elf", type=Path, nargs="?", help="matching unstripped ELF")
    parser.add_argument("--symbols", type=Path, help="matching exported nm symbol table")
    parser.add_argument("--nm", default="aarch64-none-elf-nm")
    args = parser.parse_args()
    if (args.elf is None) == (args.symbols is None):
        parser.error("provide exactly one ELF or --symbols table")
    listing = (args.symbols.read_text(encoding="utf-8") if args.symbols else
               subprocess.check_output(
                   [args.nm, "-S", "-n", "--defined-only", str(args.elf)], text=True))
    symbols = Symbols(listing)
    print(symbols.annotate(args.log.read_text(encoding="utf-8", errors="replace")), end="")

if __name__ == "__main__":
    main()
