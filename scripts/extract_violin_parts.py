#!/usr/bin/env python3
"""Extract violin parts from multi-instrument MIDI files (e.g., string quartets).

Looks for tracks named 'Violin' (or similar) and writes them as separate MIDI files.
Falls back to selecting the highest-pitched track if no name match is found.

Usage: python scripts/extract_violin_parts.py [--input-dir DIR] [--output-dir DIR]
"""

import argparse
from pathlib import Path

import pretty_midi
from tqdm import tqdm

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_INPUT = DATA_DIR / "solo_violin" / "openscore"
DEFAULT_OUTPUT = DATA_DIR / "solo_violin" / "openscore_violin1"

VIOLIN_KEYWORDS = ["violin", "violino", "vln", "vl."]


def mean_pitch(instrument: pretty_midi.Instrument) -> float:
    if not instrument.notes:
        return 0
    return sum(n.pitch for n in instrument.notes) / len(instrument.notes)


def find_violin_track(pm: pretty_midi.PrettyMIDI) -> pretty_midi.Instrument | None:
    """Find the Violin 1 track by name, falling back to highest mean pitch."""
    # Try name matching — prefer "Violin 1" or "Violin I" over generic "Violin"
    candidates = []
    for inst in pm.instruments:
        name = (inst.name or "").lower()
        if any(kw in name for kw in VIOLIN_KEYWORDS):
            candidates.append(inst)

    if candidates:
        # Prefer "1" or "i" in name, else take first
        for c in candidates:
            name = (c.name or "").lower()
            if "1" in name or " i" in name:
                return c
        return candidates[0]

    # Fallback: highest mean pitch (violin is typically highest in a quartet)
    non_drum = [i for i in pm.instruments if not i.is_drum and i.notes]
    if non_drum:
        return max(non_drum, key=mean_pitch)

    return None


def extract_one(midi_path: Path, output_dir: Path) -> Path | None:
    """Extract violin part from a MIDI file."""
    out_path = output_dir / midi_path.name

    try:
        pm = pretty_midi.PrettyMIDI(str(midi_path))
    except Exception:
        return None

    violin = find_violin_track(pm)
    if violin is None or not violin.notes:
        return None

    # Create new MIDI with just the violin part, preserving tempo
    tempo_changes = pm.get_tempo_changes()
    initial_tempo = tempo_changes[1][0] if len(tempo_changes[1]) > 0 else 120.0
    new_pm = pretty_midi.PrettyMIDI(initial_tempo=float(initial_tempo))

    new_inst = pretty_midi.Instrument(program=40, name="Violin")  # program 40 = violin
    new_inst.notes = list(violin.notes)
    new_pm.instruments.append(new_inst)

    new_pm.write(str(out_path))
    return out_path


def main():
    parser = argparse.ArgumentParser(description="Extract violin parts from MIDI")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    midi_files = sorted(args.input_dir.glob("*.mid")) + sorted(args.input_dir.glob("*.midi"))
    print(f"Found {len(midi_files)} MIDI files in {args.input_dir}")

    args.output_dir.mkdir(parents=True, exist_ok=True)

    extracted = 0
    for f in tqdm(midi_files, desc="Extracting violin"):
        result = extract_one(f, args.output_dir)
        if result:
            extracted += 1

    print(f"\nExtracted violin parts from {extracted}/{len(midi_files)} files to {args.output_dir}")


if __name__ == "__main__":
    main()
