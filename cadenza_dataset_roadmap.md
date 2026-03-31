# Cadenza Generator — Dataset Gathering Roadmap

## Overview

This roadmap covers the end-to-end process for assembling the three-tier dataset needed to train the cadenza generator. The plan is ordered by effort-to-value ratio: start with sources that require no custom pipeline, then progressively build toward the harder, higher-value data.

---

## Critical Implementation Note: MuseScore API

**The MuseScore public REST API was shut down.** Do not plan around it. The options are:

- **PDMX** (recommended) — a pre-built, 250K+ score public domain dataset already scraped from MuseScore, available on Zenodo. No scraping required. Filter it programmatically.
- **dl-librescore** — a community scraper (`github.com/LibreScore/dl-librescore`) that can download individual scores. Viable for targeted downloads (e.g. scores tagged "cadenza") but against MuseScore's ToS for bulk use. Use sparingly and respectfully.
- **Manual export** — MuseScore desktop app can batch-export `.mscz` files to MIDI/MusicXML via command line: `mscore -o output.mid input.mscz`. Useful for processing any `.mscz` files you obtain.

**IMSLP** has a MediaWiki-based API (`imslp.org/wiki/IMSLP:API`) for listing works and composers, accessible via the `imslp` Python package (`pip install imslp`). It uses `mwclient` under the hood. You can enumerate works programmatically, but file downloads still require the `imslpdisclaimeraccepted` cookie and rate-limiting. Mass downloading is explicitly against their ToS — use a polite crawl delay (≥2s between requests) and target specific, known URLs.

---

## Phase 1: Zero-Pipeline Sources (Week 1)

These require no custom tooling — download and filter.

### 1.1 PDMX Dataset
**What:** 250,000+ public domain MusicXML scores scraped from MuseScore, with rich metadata.  
**Why first:** Largest available copyright-free symbolic music dataset. Already includes MIDI files. Instrument tags in metadata allow filtering to violin without any OMR.  
**Where:** `zenodo.org/records/13763756`  
**How:**
```bash
# Download and untar (~several GB)
wget https://zenodo.org/records/13763756/files/PDMX.tar.gz
tar -xzf PDMX.tar.gz -C ./data/pdmx/

# Filter to violin using the metadata CSV
import pandas as pd
df = pd.read_csv('PDMX.csv')
violin = df[df['tags'].str.contains('violin', case=False, na=False)]
solo_violin = violin[violin['n_tracks'] == 1]  # solo only
high_quality = solo_violin[solo_violin['is_rated'] == True]
```
**Expected yield:** ~1,000–3,000 solo violin pieces in MusicXML + MIDI format.  
**Effort:** Low — filter script only.

---

### 1.2 Pre-built Violin Datasets
Download these directly — no pipeline needed.

| Dataset | URL | Format | What it provides |
|---|---|---|---|
| Bach Violin Sonatas & Partitas | `github.com/salu133445/bach-violin-dataset` | MusicXML + audio | BWV 1001–1006, clean, with score alignments |
| Violin MIDI Dataset (ISMIR 2023) | `zenodo.org/records/13736820` | MIDI (with pitch bends) | Violin pieces from IMSLP/MuseScore, audio-aligned |
| URMP Dataset | `labsites.rochester.edu/air/projects/URMP.html` | MIDI + audio | 44 chamber pieces, isolated violin tracks |
| OpenScore String Quartets | `github.com/OpenScore/StringQuartets` | MusicXML (CC0) | ~100 string quartets, clean professional encoding |
| MusicNet | `zenodo.org/record/5120004` | MIDI + annotations | 330 classical pieces, includes violin concertos |

**Effort:** Download + convert MusicXML → MIDI via `music21` where needed.

```python
import music21
score = music21.converter.parse('score.mxl')
score.write('midi', 'score.mid')
```

---

### 1.3 Baseline Harmonic Context Data (Tier 3 Encoder Pretraining)
These teach the encoder to understand classical concerto structure. Piano-only is fine here.

| Dataset | URL | Notes |
|---|---|---|
| MAESTRO v3 | `magenta.tensorflow.org/datasets/maestro` | ~1,200 piano pieces, MIDI + audio |
| GiantMIDI-Piano | `github.com/bytedance/GiantMIDI-Piano` | ~10,000 classical piano MIDI |
| JSB Chorales | `github.com/czhuang/JSB-Chorales-dataset` | 382 Bach chorales, JSON/MIDI |
| Kunstderfuge | `kunstderfuge.com` | ~17,000 classical MIDI, free download |

**Effort:** Direct download, minimal processing.

---

## Phase 2: Targeted IMSLP Harvest (Weeks 2–3)

These are the highest-value files and require the IMSLP scraping pipeline.

### 2.1 Cadenza PDF Target List

The following IMSLP pages are confirmed to have standalone cadenza PDFs. This is your Tier 1 priority list. Download these individually and manually:

**Beethoven Violin Concerto Op.61:**
- Joachim cadenza (standard edition)
- Kreisler cadenza
- Multiple others on the IMSLP page

**Brahms Violin Concerto Op.77:**
- Joachim cadenza (4 pages, widely used)
- Kreisler cadenza
- Several community-typeset versions available

**Mozart Violin Concertos Nos. 3–5 (K.216, K.218, K.219):**
- Multiple cadenzas per concerto, many typeset as clean PDFs

**Paganini Violin Concerto No.1 Op.6:**
- Several standalone cadenza PDFs confirmed on IMSLP

**Tchaikovsky Violin Concerto Op.35:**
- Standalone cadenza PDF typeset in 2024 available

**Total estimate:** ~30–50 PDFs, ~80–120 pages. Manageable to download by hand from the IMSLP pages above.

### 2.2 Solo Violin Works for OMR (Tier 2 Supplement)

Use the `imslp` Python package to enumerate and selectively download:

```python
import imslp

client = imslp.client.IMSLPClient()

# List works by composer — use this to build a download queue
paganini_works = client.list_works("Paganini, Niccolò")
bach_works = client.list_works("Bach, Johann Sebastian")

# Then filter for solo violin works and download PDFs
# Always set imslpdisclaimeraccepted=yes cookie
# Always add time.sleep(2) between requests
```

**Priority works for OMR:**
- Paganini 24 Caprices Op.1 (24 short pieces, very idiomatic)
- Ysaÿe 6 Solo Sonatas Op.27
- Bartók Solo Sonata Sz.117
- Telemann 12 Fantasias for Solo Violin
- Wieniawski Études-Caprices Op.18

**Total estimate:** ~15 works, ~200 pages.

---

## Phase 3: OMR Pipeline (Weeks 3–4)

Process all downloaded PDFs into clean MIDI.

### 3.1 OMR Tool Setup

```bash
# Install Oemer (Python, easier to automate)
pip install oemer

# Install Audiveris (Java, better for manual correction)
# Download from: github.com/Audiveris/audiveris/releases
# Requires Java 11+
```

### 3.2 Automated Batch Pipeline

```python
import subprocess
import os
from pathlib import Path
import music21

def pdf_to_midi(pdf_path: str, output_dir: str, tool: str = "oemer") -> str:
    """Convert PDF to MIDI via OMR → MusicXML → MIDI."""
    pdf = Path(pdf_path)
    out = Path(output_dir)
    out.mkdir(exist_ok=True)

    # Step 1: OMR → MusicXML
    if tool == "oemer":
        subprocess.run(["oemer", str(pdf), "--output-dir", str(out)], check=True)
        xml_path = out / (pdf.stem + ".musicxml")
    elif tool == "audiveris":
        subprocess.run([
            "java", "-jar", "Audiveris.jar",
            "-batch", "-export", "-output", str(out), str(pdf)
        ], check=True)
        xml_path = out / (pdf.stem + ".mxl")

    # Step 2: MusicXML → MIDI via music21
    score = music21.converter.parse(str(xml_path))
    midi_path = out / (pdf.stem + ".mid")
    score.write("midi", str(midi_path))
    return str(midi_path)
```

### 3.3 OMR Strategy by Document Type

| Document Type | Recommended Tool | Expected Accuracy | Post-process? |
|---|---|---|---|
| Clean typeset PDF (modern edition) | Oemer | 80–90% pitch | Auto only |
| Clean typeset PDF (IMSLP engraving) | Oemer or Audiveris | 75–85% pitch | Auto + spot check |
| Scanned score (older edition) | Audiveris | 60–75% pitch | Manual correction |
| Cadenza PDFs (Tier 1) | Audiveris + manual | Target 95%+ | Full manual pass |

**For Tier 1 cadenza PDFs specifically:** Run Audiveris, then open the `.omr` output in Audiveris's GUI editor, correct errors, then export to MusicXML. Given there are only ~50 pages of Tier 1 material, a full manual correction pass is feasible and critical — these files are your most valuable training data.

### 3.4 Post-OMR Validation

Run this after every OMR conversion before adding to the dataset:

```python
import music21
import pretty_midi

def validate_violin_midi(midi_path: str) -> dict:
    """Check a MIDI file for violin-specific validity."""
    pm = pretty_midi.PrettyMIDI(midi_path)
    
    VIOLIN_LOW = 55   # G3
    VIOLIN_HIGH = 100  # E7
    
    results = {
        "out_of_range_notes": 0,
        "total_notes": 0,
        "polyphony_violations": 0,  # >2 simultaneous notes
        "empty": False,
    }
    
    for instrument in pm.instruments:
        notes = instrument.notes
        results["total_notes"] += len(notes)
        
        if len(notes) == 0:
            results["empty"] = True
            continue
        
        for note in notes:
            if note.pitch < VIOLIN_LOW or note.pitch > VIOLIN_HIGH:
                results["out_of_range_notes"] += 1
        
        # Check max simultaneous notes
        # (simplified — full check requires onset/offset analysis)
    
    results["range_error_rate"] = (
        results["out_of_range_notes"] / results["total_notes"]
        if results["total_notes"] > 0 else 1.0
    )
    return results

# Reject files with >15% out-of-range notes (likely octave errors from OMR)
# Flag files with >5% for manual review
```

---

## Phase 4: Pair Construction (Week 5)

Build the supervised (concerto context → cadenza) training pairs.

### 4.1 Pairing Strategy

For each cadenza MIDI you have, find or construct the matching concerto context:

```
Cadenza MIDI:     joachim_beethoven_op61.mid
Concerto MIDI:    beethoven_violin_concerto_op61_mvt1.mid  (from MusicNet or IMSLP)
Pair:             (last 32 bars before cadenza point, cadenza)
```

**Where to find concerto MIDIs:**
- MusicNet — has Beethoven, Mozart, Brahms concerto movements with annotations
- IMSLP download (violin part only, not full score, to keep it manageable)
- Kunstderfuge classical MIDI archive

### 4.2 Cadenza Cue Point Detection

```python
import music21

def find_cadenza_cue(score_path: str) -> list:
    """Find dominant 7th + fermata — the classical cadenza insertion point."""
    score = music21.converter.parse(score_path)
    cue_points = []
    
    for measure in score.parts[0].getElementsByClass('Measure'):
        for chord in measure.getElementsByClass('Chord'):
            # Check for fermata
            has_fermata = any(
                isinstance(e, music21.expressions.Fermata)
                for e in chord.expressions
            )
            if has_fermata:
                # Check for dominant 7th quality (V7 chord)
                # music21 can analyze this via Roman numeral analysis
                cue_points.append({
                    "measure": measure.number,
                    "offset": chord.offset,
                })
    
    return cue_points
```

### 4.3 Pair File Structure

Organize paired data as:

```
data/
  pairs/
    beethoven_op61_joachim/
      concerto_context.mid   # Last 32 bars before cadenza
      cadenza.mid             # Joachim's cadenza
      metadata.json           # Composer, concerto, cadenza author, key, tempo
    brahms_op77_kreisler/
      concerto_context.mid
      cadenza.mid
      metadata.json
    ...
  solo_violin/               # Tier 2 — unpaired solo violin files
    bach_bwv1001_mov1.mid
    paganini_caprice_01.mid
    ...
  encoder_context/           # Tier 3 — piano/orchestral for encoder pretraining
    ...
```

---

## Phase 5: Dataset Validation & Statistics (Week 6)

Before training, verify the assembled dataset is sound.

### 5.1 Target Counts

| Tier | Target (raw) | Notes |
|---|---|---|
| Tier 1 — cadenza pairs | 80–150 pairs | After OMR + manual correction |
| Tier 2 — solo violin | 2,000–4,000 pieces | PDMX + pre-built datasets + OMR |
| Tier 3 — encoder context | 10,000+ pieces | MAESTRO + GiantMIDI + MusicNet |

### 5.2 Quality Checks

Run across the full dataset before handing off to the training pipeline:

- Range error rate < 5% per file
- No empty tracks
- Duration > 15 seconds (exclude fragments)
- Polyphony ≤ 2 simultaneous notes (violin constraint)
- At least 50 notes per file (exclude incidental fragments)
- Tier 1 pairs: concerto key matches cadenza key

### 5.3 Final Catalog

Produce a `dataset_catalog.csv` with columns:

```
path, tier, source, composer, work, key, tempo, n_notes,
duration_sec, range_error_rate, is_cadenza, paired_concerto_path,
omr_processed, manually_corrected, license
```

This catalog drives both the training pipeline and any later auditing.

---

## Tools & Dependencies Summary

```bash
# Core data tools
pip install music21 pretty_midi miditok pandas mwclient imslp oemer

# MuseScore CLI (for .mscz → MIDI batch conversion)
# Install MuseScore 4 from musescore.org, then:
# mscore4 -o output.mid input.mscz

# Audiveris (Java OMR, for manual correction workflow)
# github.com/Audiveris/audiveris/releases — requires JDK 11+
```

---

## Summary Timeline

| Week | Phase | Key Deliverable |
|---|---|---|
| 1 | Download PDMX, pre-built datasets, Tier 3 data | Raw file library (~13,000+ pieces) |
| 2 | Enumerate IMSLP cadenza pages, begin targeted downloads | ~50 cadenza PDFs in hand |
| 3 | Run OMR on Tier 2 supplement, begin Tier 1 manual correction | OMR output for ~200 pages |
| 4 | Complete Tier 1 manual correction in Audiveris | ~100–150 clean cadenza MIDIs |
| 5 | Build pairs, detect cadenza cue points, pair with concerto excerpts | Paired dataset assembled |
| 6 | Validate, catalog, hand off to training pipeline | `dataset_catalog.csv` + clean file tree |
