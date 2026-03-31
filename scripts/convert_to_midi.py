#!/usr/bin/env python3
"""Convert MusicXML files in the data directory to MIDI using music21.

Usage: python scripts/convert_to_midi.py [--input-dir DIR] [--dry-run]
"""

import argparse
from pathlib import Path

from tqdm import tqdm

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def find_musicxml_files(root: Path) -> list[Path]:
    """Find all MusicXML files that don't already have a corresponding MIDI."""
    xml_files = []
    for ext in ("*.musicxml", "*.mxl", "*.xml"):
        for f in root.rglob(ext):
            # Skip if a .mid already exists alongside
            midi_sibling = f.with_suffix(".mid")
            if not midi_sibling.exists():
                xml_files.append(f)
    return sorted(xml_files)


def convert_one(xml_path: Path) -> Path | None:
    """Convert a single MusicXML file to MIDI. Returns output path or None on failure."""
    import music21

    midi_path = xml_path.with_suffix(".mid")
    try:
        score = music21.converter.parse(str(xml_path))
        score.write("midi", fp=str(midi_path))
        return midi_path
    except Exception as e:
        print(f"  FAILED: {xml_path.name} — {e}")
        return None


def main():
    parser = argparse.ArgumentParser(description="Convert MusicXML to MIDI")
    parser.add_argument("--input-dir", type=Path, default=DATA_DIR,
                        help="Root directory to search for MusicXML files")
    parser.add_argument("--dry-run", action="store_true",
                        help="List files to convert without converting")
    args = parser.parse_args()

    xml_files = find_musicxml_files(args.input_dir)
    print(f"Found {len(xml_files)} MusicXML files without MIDI counterparts")

    if args.dry_run:
        for f in xml_files:
            print(f"  {f.relative_to(args.input_dir)}")
        return

    converted = 0
    for f in tqdm(xml_files, desc="Converting"):
        result = convert_one(f)
        if result:
            converted += 1

    print(f"\nConverted {converted}/{len(xml_files)} files to MIDI")


if __name__ == "__main__":
    main()
