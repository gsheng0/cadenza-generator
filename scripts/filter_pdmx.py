#!/usr/bin/env python3
"""Filter PDMX dataset for solo violin pieces and convert to MIDI.

Usage:
    1. Download PDMX from https://zenodo.org/records/13763756
    2. Extract to data/pdmx/
    3. Run: python scripts/filter_pdmx.py
"""

import argparse
import shutil
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "pdmx"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "solo_violin" / "pdmx"


def load_metadata(pdmx_dir: Path) -> pd.DataFrame:
    """Load and return the PDMX metadata CSV."""
    csv_candidates = list(pdmx_dir.glob("*.csv"))
    if not csv_candidates:
        raise FileNotFoundError(
            f"No CSV metadata file found in {pdmx_dir}. "
            "Make sure you extracted PDMX.tar.gz into data/pdmx/"
        )
    csv_path = csv_candidates[0]
    print(f"Loading metadata from {csv_path}")
    return pd.read_csv(csv_path)


def filter_solo_violin(df: pd.DataFrame) -> pd.DataFrame:
    """Filter to solo violin pieces."""
    # Filter for violin tag
    has_violin = df["tags"].str.contains("violin", case=False, na=False)
    violin_df = df[has_violin].copy()
    print(f"  Pieces with 'violin' tag: {len(violin_df)}")

    # Filter to solo (single track)
    solo = violin_df[violin_df["n_tracks"] == 1].copy()
    print(f"  Solo violin (1 track): {len(solo)}")

    # Prefer rated pieces but keep all if yield is low
    rated = solo[solo["is_rated"] == True]
    if len(rated) >= 100:
        print(f"  Rated solo violin: {len(rated)}")
        return rated
    else:
        print(f"  Only {len(rated)} rated — keeping all {len(solo)} solo violin pieces")
        return solo


def copy_files(df: pd.DataFrame, pdmx_dir: Path, output_dir: Path) -> int:
    """Copy matching MIDI/MusicXML files to the output directory."""
    output_dir.mkdir(parents=True, exist_ok=True)
    copied = 0

    for _, row in df.iterrows():
        score_id = str(row.get("id", row.get("score_id", "")))
        if not score_id:
            continue

        # Look for MIDI and MusicXML files matching this score
        for pattern in [f"**/*{score_id}*.mid", f"**/*{score_id}*.midi",
                        f"**/*{score_id}*.musicxml", f"**/*{score_id}*.mxl"]:
            for src in pdmx_dir.glob(pattern):
                dst = output_dir / src.name
                if not dst.exists():
                    shutil.copy2(src, dst)
                    copied += 1

    return copied


def main():
    parser = argparse.ArgumentParser(description="Filter PDMX for solo violin")
    parser.add_argument("--pdmx-dir", type=Path, default=DATA_DIR,
                        help="Path to extracted PDMX directory")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR,
                        help="Output directory for filtered files")
    args = parser.parse_args()

    print(f"PDMX directory: {args.pdmx_dir}")
    print(f"Output directory: {args.output_dir}")

    if not args.pdmx_dir.exists():
        print(
            "\nPDMX data not found. Download it first:\n"
            "  wget https://zenodo.org/records/13763756/files/PDMX.tar.gz\n"
            "  tar -xzf PDMX.tar.gz -C data/pdmx/\n"
        )
        return

    df = load_metadata(args.pdmx_dir)
    print(f"Total scores in PDMX: {len(df)}")

    filtered = filter_solo_violin(df)
    filtered.to_csv(args.output_dir.parent / "pdmx_filtered_metadata.csv", index=False)
    print(f"\nFiltered metadata saved.")

    copied = copy_files(filtered, args.pdmx_dir, args.output_dir)
    print(f"Copied {copied} files to {args.output_dir}")


if __name__ == "__main__":
    main()
