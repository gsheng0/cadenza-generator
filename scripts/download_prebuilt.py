#!/usr/bin/env python3
"""Download and organize pre-built violin and encoder context datasets.

Usage: python scripts/download_prebuilt.py [--dataset NAME]

Datasets:
  bach-violin       Bach Violin Sonatas & Partitas (GitHub)
  openscore-sq      OpenScore String Quartets (GitHub)
  jsb-chorales      JSB Chorales (GitHub)
  maestro           MAESTRO v3 piano MIDI (Google)
  all               Download all of the above
"""

import argparse
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent / "data"

DATASETS = {
    "bach-violin": {
        "url": "https://github.com/salu133445/bach-violin-dataset.git",
        "type": "git",
        "dest": "prebuilt/bach-violin",
        "tier": 2,
        "description": "Bach Solo Violin Sonatas & Partitas BWV 1001-1006",
    },
    "openscore-sq": {
        "url": "https://github.com/OpenScore/StringQuartets.git",
        "type": "git",
        "dest": "prebuilt/openscore-string-quartets",
        "tier": 2,
        "description": "OpenScore String Quartets (~100 pieces, CC0)",
    },
    "jsb-chorales": {
        "url": "https://github.com/czhuang/JSB-Chorales-dataset.git",
        "type": "git",
        "dest": "encoder_context/jsb-chorales",
        "tier": 3,
        "description": "382 Bach Chorales (encoder pretraining)",
    },
    "maestro": {
        "url": "https://storage.googleapis.com/magentadata/datasets/maestro/v3.0.0/maestro-v3.0.0-midi.zip",
        "type": "zip",
        "dest": "encoder_context/maestro",
        "tier": 3,
        "description": "MAESTRO v3 ~1200 piano MIDI performances",
    },
}


def clone_repo(url: str, dest: Path):
    """Shallow clone a git repository."""
    if dest.exists() and any(dest.iterdir()):
        print(f"  Already exists: {dest}")
        return
    dest.mkdir(parents=True, exist_ok=True)
    print(f"  Cloning {url} ...")
    subprocess.run(
        ["git", "clone", "--depth", "1", url, str(dest)],
        check=True,
    )


def download_zip(url: str, dest: Path):
    """Download and extract a zip archive."""
    dest.mkdir(parents=True, exist_ok=True)
    zip_path = dest / "download.zip"

    if any(dest.glob("**/*.mid")) or any(dest.glob("**/*.midi")):
        print(f"  Already has MIDI files: {dest}")
        return

    print(f"  Downloading {url} ...")
    subprocess.run(["curl", "-L", "-o", str(zip_path), url], check=True)

    print(f"  Extracting to {dest} ...")
    subprocess.run(["unzip", "-q", "-o", str(zip_path), "-d", str(dest)], check=True)
    zip_path.unlink()


def download_dataset(name: str):
    """Download a single dataset by name."""
    info = DATASETS[name]
    dest = BASE_DIR / info["dest"]

    print(f"\n[Tier {info['tier']}] {info['description']}")

    if info["type"] == "git":
        clone_repo(info["url"], dest)
    elif info["type"] == "zip":
        download_zip(info["url"], dest)


def main():
    parser = argparse.ArgumentParser(description="Download pre-built datasets")
    parser.add_argument(
        "--dataset", "-d",
        choices=list(DATASETS.keys()) + ["all"],
        default="all",
        help="Which dataset to download (default: all)",
    )
    args = parser.parse_args()

    targets = list(DATASETS.keys()) if args.dataset == "all" else [args.dataset]

    print("Cadenza Generator — Dataset Downloader")
    print("=" * 40)

    for name in targets:
        try:
            download_dataset(name)
        except subprocess.CalledProcessError as e:
            print(f"  ERROR downloading {name}: {e}", file=sys.stderr)
            continue

    print("\nDone. Run 'python scripts/convert_to_midi.py' to convert MusicXML files.")


if __name__ == "__main__":
    main()
