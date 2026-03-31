#!/usr/bin/env python3
"""Download cadenza PDFs from IMSLP concerto pages.

Filters PDF files by name to find cadenza-specific uploads.
Uses polite crawl delay (2.5s between requests).

Usage: python scripts/download_cadenzas.py [--dry-run]
"""

import argparse
import json
import re
import time
from pathlib import Path

import mwclient
import requests as req

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CADENZA_DIR = DATA_DIR / "cadenza_pdfs"
CRAWL_DELAY = 2.5

# Concerto pages known to contain cadenza PDFs
CONCERTO_PAGES = {
    "beethoven_op61": "Violin Concerto in D major, Op.61 (Beethoven, Ludwig van)",
    "brahms_op77": "Violin Concerto, Op.77 (Brahms, Johannes)",
    "mozart_k216": "Violin Concerto No.3 in G major, K.216 (Mozart, Wolfgang Amadeus)",
    "mozart_k218": "Violin Concerto No.4 in D major, K.218 (Mozart, Wolfgang Amadeus)",
    "mozart_k219": "Violin Concerto No.5 in A major, K.219 (Mozart, Wolfgang Amadeus)",
    "paganini_op6": "Violin Concerto No.1, Op.6 (Paganini, Niccolò)",
    "tchaikovsky_op35": "Violin Concerto, Op.35 (Tchaikovsky, Pyotr)",
    "viotti_no22": "Violin Concerto No.22 in A minor (Viotti, Giovanni Battista)",
}

# Standalone cadenza pages
STANDALONE_PAGES = {
    "hellmesberger_6cadenzen": "6 Cadenzen (Hellmesberger Sr., Joseph)",
}

# Keywords that indicate a file is a cadenza
CADENZA_KEYWORDS = [
    "cadenz", "kadenz", "cadence",
]

# Keywords that indicate it's NOT a cadenza (to filter out full scores, parts, etc.)
EXCLUDE_KEYWORDS = [
    "full score", "conductor", "flute", "oboe", "clarinet", "bassoon",
    "horn", "trumpet", "timpani", "cello", "viola part", "violin-ii",
    "violin 2", "vln-ii", "vln ii", "basso", "bass part",
]


def is_cadenza_pdf(filename: str) -> bool:
    """Check if a PDF filename likely contains a cadenza."""
    name_lower = filename.lower()

    # Must end in .pdf
    if not name_lower.endswith(".pdf"):
        return False

    # Check for cadenza keywords
    has_cadenza_keyword = any(kw in name_lower for kw in CADENZA_KEYWORDS)

    # Check exclusions
    has_exclude = any(kw in name_lower for kw in EXCLUDE_KEYWORDS)

    return has_cadenza_keyword and not has_exclude


def get_page_pdfs(site, page_title: str) -> list[dict]:
    """Get all PDF file info from an IMSLP page."""
    pdfs = []
    page = site.pages[page_title]
    if not page.exists:
        return pdfs

    for img in page.images():
        if img.name.lower().endswith(".pdf"):
            info = img.imageinfo
            url = info.get("url", "") if info else ""
            size = info.get("size", 0) if info else 0
            pdfs.append({
                "name": img.name,
                "url": url,
                "size": size,
            })
    return pdfs


def download_file(url: str, dest: Path) -> bool:
    """Download a file with IMSLP disclaimer cookie."""
    if dest.exists():
        return True

    headers = {"User-Agent": "CadenzaGenerator/1.0 (research; polite crawl)"}
    cookies = {"imslpdisclaimeraccepted": "yes"}

    # IMSLP returns protocol-relative URLs
    if url.startswith("//"):
        url = "https:" + url

    try:
        resp = req.get(url, headers=headers, cookies=cookies, timeout=60)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
        return True
    except Exception as e:
        print(f"    FAILED: {e}")
        return False


def safe_filename(name: str) -> str:
    """Convert IMSLP file name to a safe local filename."""
    # Remove "File:" prefix
    name = re.sub(r"^File:", "", name)
    # Replace problematic characters
    name = name.replace("/", "_").replace("\\", "_")
    return name


def main():
    parser = argparse.ArgumentParser(description="Download cadenza PDFs from IMSLP")
    parser.add_argument("--dry-run", action="store_true", help="List files without downloading")
    args = parser.parse_args()

    CADENZA_DIR.mkdir(parents=True, exist_ok=True)

    print("Connecting to IMSLP...")
    site = mwclient.Site("imslp.org", path="/")
    print("Connected.\n")

    manifest = []
    all_pages = {**CONCERTO_PAGES, **STANDALONE_PAGES}

    for key, page_title in all_pages.items():
        print(f"\n{'='*60}")
        print(f"[{key}] {page_title}")
        print(f"{'='*60}")

        pdfs = get_page_pdfs(site, page_title)
        time.sleep(CRAWL_DELAY)

        # For standalone pages, take all PDFs; for concerto pages, filter
        if key in STANDALONE_PAGES:
            cadenza_pdfs = pdfs
        else:
            cadenza_pdfs = [p for p in pdfs if is_cadenza_pdf(p["name"])]

        print(f"  Total PDFs: {len(pdfs)}, Cadenza PDFs: {len(cadenza_pdfs)}")

        for pdf in cadenza_pdfs:
            local_name = safe_filename(pdf["name"])
            size_kb = pdf["size"] / 1024
            print(f"  -> {local_name} ({size_kb:.0f} KB)")

            if not args.dry_run and pdf["url"]:
                dest = CADENZA_DIR / local_name
                time.sleep(CRAWL_DELAY)
                success = download_file(pdf["url"], dest)
                if success:
                    manifest.append({
                        "concerto": key,
                        "page": page_title,
                        "file": local_name,
                        "url": pdf["url"],
                        "size": pdf["size"],
                    })

    # Save manifest
    if not args.dry_run:
        manifest_path = CADENZA_DIR / "manifest.json"
        with open(manifest_path, "w") as fp:
            json.dump(manifest, fp, indent=2)
        print(f"\n\nManifest saved: {manifest_path}")
        print(f"Total cadenza PDFs downloaded: {len(manifest)}")
    else:
        print(f"\n\nDry run complete. {sum(1 for _ in all_pages)} pages scanned.")


if __name__ == "__main__":
    main()
