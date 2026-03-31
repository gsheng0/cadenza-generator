#!/usr/bin/env python3
"""Batch convert .mscx/.mscz files to MIDI using MuseScore CLI.

Usage: python scripts/convert_mscx.py [--input-dir DIR] [--output-dir DIR] [--dry-run]
"""

import argparse
import subprocess
from pathlib import Path

from tqdm import tqdm

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_INPUT = DATA_DIR / "prebuilt" / "openscore-string-quartets"
DEFAULT_OUTPUT = DATA_DIR / "solo_violin" / "openscore"


def find_mscx_files(root: Path) -> list[Path]:
    """Find all .mscx and .mscz files."""
    files = []
    for ext in ("*.mscx", "*.mscz"):
        files.extend(root.rglob(ext))
    return sorted(files)


def convert_one(mscx_path: Path, output_dir: Path) -> Path | None:
    """Convert a .mscx file to MIDI via MuseScore CLI."""
    midi_path = output_dir / (mscx_path.stem + ".mid")
    if midi_path.exists():
        return midi_path

    try:
        result = subprocess.run(
            ["mscore", "-o", str(midi_path), str(mscx_path)],
            capture_output=True, text=True, timeout=120,
        )
        if midi_path.exists():
            return midi_path
        else:
            print(f"  FAILED (no output): {mscx_path.name}")
            if result.stderr:
                print(f"    stderr: {result.stderr[:200]}")
            return None
    except subprocess.TimeoutExpired:
        print(f"  TIMEOUT: {mscx_path.name}")
        return None
    except Exception as e:
        print(f"  ERROR: {mscx_path.name} — {e}")
        return None


def main():
    parser = argparse.ArgumentParser(description="Convert .mscx to MIDI via MuseScore")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    mscx_files = find_mscx_files(args.input_dir)
    print(f"Found {len(mscx_files)} .mscx/.mscz files in {args.input_dir}")

    if args.dry_run:
        for f in mscx_files:
            print(f"  {f.relative_to(args.input_dir)}")
        return

    args.output_dir.mkdir(parents=True, exist_ok=True)

    converted = 0
    for f in tqdm(mscx_files, desc="Converting"):
        result = convert_one(f, args.output_dir)
        if result:
            converted += 1

    print(f"\nConverted {converted}/{len(mscx_files)} files to MIDI in {args.output_dir}")


if __name__ == "__main__":
    main()
