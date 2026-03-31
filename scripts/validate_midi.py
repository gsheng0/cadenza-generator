#!/usr/bin/env python3
"""Validate MIDI files for violin-specific constraints.

Usage: python scripts/validate_midi.py [--input-dir DIR] [--report report.csv]
"""

import argparse
import csv
from pathlib import Path

import pretty_midi
from tqdm import tqdm

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

VIOLIN_LOW = 55    # G3
VIOLIN_HIGH = 100  # E7
MIN_NOTES = 50
MIN_DURATION_SEC = 15.0
MAX_RANGE_ERROR_RATE = 0.15
REVIEW_RANGE_ERROR_RATE = 0.05


def validate_one(midi_path: Path) -> dict:
    """Validate a single MIDI file against violin constraints."""
    result = {
        "path": str(midi_path),
        "total_notes": 0,
        "out_of_range": 0,
        "range_error_rate": 1.0,
        "duration_sec": 0.0,
        "max_polyphony": 0,
        "empty": False,
        "status": "unknown",
    }

    try:
        pm = pretty_midi.PrettyMIDI(str(midi_path))
    except Exception as e:
        result["status"] = f"parse_error: {e}"
        return result

    result["duration_sec"] = pm.get_end_time()

    all_notes = []
    for inst in pm.instruments:
        all_notes.extend(inst.notes)

    result["total_notes"] = len(all_notes)

    if len(all_notes) == 0:
        result["empty"] = True
        result["status"] = "reject_empty"
        return result

    # Range check
    for note in all_notes:
        if note.pitch < VIOLIN_LOW or note.pitch > VIOLIN_HIGH:
            result["out_of_range"] += 1

    result["range_error_rate"] = result["out_of_range"] / result["total_notes"]

    # Polyphony check (simplified: bucket notes by 50ms windows)
    if all_notes:
        from collections import Counter
        buckets = Counter()
        for note in all_notes:
            bucket = int(note.start * 20)  # 50ms resolution
            buckets[bucket] += 1
        result["max_polyphony"] = max(buckets.values())

    # Status
    if result["total_notes"] < MIN_NOTES:
        result["status"] = "reject_fragment"
    elif result["duration_sec"] < MIN_DURATION_SEC:
        result["status"] = "reject_short"
    elif result["range_error_rate"] > MAX_RANGE_ERROR_RATE:
        result["status"] = "reject_range"
    elif result["range_error_rate"] > REVIEW_RANGE_ERROR_RATE:
        result["status"] = "review"
    else:
        result["status"] = "pass"

    return result


def main():
    parser = argparse.ArgumentParser(description="Validate violin MIDI files")
    parser.add_argument("--input-dir", type=Path, default=DATA_DIR,
                        help="Root directory to search for MIDI files")
    parser.add_argument("--report", type=Path, default=DATA_DIR / "validation_report.csv",
                        help="Output CSV report path")
    args = parser.parse_args()

    midi_files = sorted(args.input_dir.rglob("*.mid")) + sorted(args.input_dir.rglob("*.midi"))
    print(f"Found {len(midi_files)} MIDI files")

    results = []
    for f in tqdm(midi_files, desc="Validating"):
        results.append(validate_one(f))

    # Summary
    statuses = {}
    for r in results:
        statuses[r["status"]] = statuses.get(r["status"], 0) + 1

    print(f"\nValidation Results:")
    for status, count in sorted(statuses.items()):
        print(f"  {status}: {count}")

    # Write report
    if results:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with open(args.report, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=results[0].keys())
            writer.writeheader()
            writer.writerows(results)
        print(f"\nReport saved to {args.report}")


if __name__ == "__main__":
    main()
