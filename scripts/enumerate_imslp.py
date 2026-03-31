#!/usr/bin/env python3
"""Enumerate and download cadenza PDFs and solo violin works from IMSLP.

Uses mwclient to query the IMSLP MediaWiki API directly, plus known
page URLs from the roadmap for targeted cadenza downloads.

Usage:
    python scripts/enumerate_imslp.py --list-cadenzas
    python scripts/enumerate_imslp.py --list-solo-violin
    python scripts/enumerate_imslp.py --download-cadenzas
"""

import argparse
import json
import time
from pathlib import Path

import mwclient
import requests

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CADENZA_DIR = DATA_DIR / "cadenza_pdfs"
SOLO_VIOLIN_DIR = DATA_DIR / "solo_violin_pdfs"

# Rate limiting: IMSLP requires polite crawling
CRAWL_DELAY = 2.5  # seconds between requests

# Known IMSLP pages with standalone cadenza PDFs (from roadmap)
CADENZA_PAGES = [
    # Beethoven Violin Concerto Op.61 cadenzas
    "Cadenzas to Beethoven's Violin Concerto (Joachim, Joseph)",
    "Cadenzas to Beethoven's Violin Concerto (Kreisler, Fritz)",
    "Cadenza for Beethoven's Violin Concerto (Auer, Leopold)",
    "Cadenzas to Beethoven's Violin Concerto (Ysaÿe, Eugène)",
    "Cadenzas to Beethoven's Violin Concerto (Busoni, Ferruccio)",
    "Cadenza for Beethoven's Violin Concerto (Wilhelmj, August)",
    # Brahms Violin Concerto Op.77 cadenzas
    "Cadenza for Brahms' Violin Concerto (Joachim, Joseph)",
    "Cadenza for Brahms' Violin Concerto (Kreisler, Fritz)",
    "Cadenza for Brahms' Violin Concerto (Auer, Leopold)",
    "Cadenza for Brahms' Violin Concerto (Ysaÿe, Eugène)",
    "Cadenza for Brahms' Violin Concerto (Busoni, Ferruccio)",
    # Mozart Violin Concerto cadenzas
    "Cadenzas for Mozart's Violin Concertos (Joachim, Joseph)",
    "Cadenzas for Mozart's Violin Concerto No.3 (Franko, Sam)",
    "Cadenzas for Mozart's Violin Concerto No.4 (Joachim, Joseph)",
    "Cadenzas for Mozart's Violin Concerto No.5 (Joachim, Joseph)",
    "Cadenza for Mozart's Violin Concerto No.5 (Ysaÿe, Eugène)",
    # Paganini cadenzas
    "Cadenza for Paganini's Violin Concerto No.1 (Sauret, Émile)",
    "Cadenza for Paganini's Violin Concerto No.1 (Wilhelmj, August)",
    # Tchaikovsky cadenzas
    "Cadenza for Tchaikovsky's Violin Concerto (Auer, Leopold)",
    # Viotti cadenzas
    "Cadenzas for Viotti's Violin Concerto No.22 (Joachim, Joseph)",
]

# Solo violin works for OMR (Tier 2 supplement)
SOLO_VIOLIN_WORKS = [
    "24 Caprices for Solo Violin, Op.1 (Paganini, Niccolò)",
    "6 Sonatas for Solo Violin, Op.27 (Ysaÿe, Eugène)",
    "Sonata for Solo Violin, Sz.117 (Bartók, Béla)",
    "12 Fantasias for Solo Violin, TWV 40:14-25 (Telemann, Georg Philipp)",
    "Études-Caprices, Op.18 (Wieniawski, Henryk)",
    "Sonatas and Partitas for Solo Violin, BWV 1001-1006 (Bach, Johann Sebastian)",
]


def get_imslp_site():
    """Connect to IMSLP MediaWiki API."""
    site = mwclient.Site("imslp.org", path="/")
    return site


def search_category(site, category_name: str, limit: int = 100) -> list[str]:
    """List pages in an IMSLP category."""
    results = []
    category = site.categories[category_name]
    for page in category:
        results.append(page.name)
        if len(results) >= limit:
            break
    return results


def search_for_cadenzas(site) -> list[dict]:
    """Search IMSLP for pages containing 'cadenza' and 'violin'."""
    results = []

    # Search via the API
    search_results = site.search("cadenza violin", what="text", limit=50)
    for result in search_results:
        title = result.get("title", "")
        if "cadenza" in title.lower() and "violin" in title.lower():
            results.append({
                "title": title,
                "snippet": result.get("snippet", "")[:200],
            })
        time.sleep(0.5)

    return results


def get_file_urls(site, page_title: str) -> list[dict]:
    """Get downloadable file URLs from an IMSLP work page."""
    files = []
    try:
        page = site.pages[page_title]
        if not page.exists:
            print(f"  Page not found: {page_title}")
            return files

        # Get all images/files linked from the page
        for image in page.images():
            name = image.name
            if name.lower().endswith((".pdf", ".mid", ".midi", ".mxl", ".musicxml")):
                # Get the actual file URL
                info = image.imageinfo
                if info:
                    url = info.get("url", "")
                    files.append({
                        "name": name,
                        "url": url,
                        "size": info.get("size", 0),
                    })
    except Exception as e:
        print(f"  Error fetching {page_title}: {e}")

    return files


def download_file(url: str, dest_path: Path) -> bool:
    """Download a file from IMSLP with the disclaimer cookie."""
    if dest_path.exists():
        print(f"  Already exists: {dest_path.name}")
        return True

    headers = {
        "User-Agent": "CadenzaGenerator/1.0 (research; polite crawl)",
    }
    cookies = {
        "imslpdisclaimeraccepted": "yes",
    }

    try:
        resp = requests.get(url, headers=headers, cookies=cookies, timeout=30)
        resp.raise_for_status()
        dest_path.write_bytes(resp.content)
        print(f"  Downloaded: {dest_path.name} ({len(resp.content)} bytes)")
        return True
    except Exception as e:
        print(f"  Failed: {dest_path.name} — {e}")
        return False


def list_cadenza_pages(site):
    """List known cadenza pages and check which exist on IMSLP."""
    print("Known cadenza pages from roadmap:")
    print("=" * 60)

    found = []
    for title in CADENZA_PAGES:
        page = site.pages[title]
        exists = page.exists
        status = "FOUND" if exists else "NOT FOUND"
        print(f"  [{status}] {title}")
        if exists:
            found.append(title)
        time.sleep(CRAWL_DELAY)

    print(f"\n{len(found)}/{len(CADENZA_PAGES)} pages found on IMSLP")

    # Also search for cadenzas we might have missed
    print("\nSearching for additional cadenza pages...")
    additional = search_for_cadenzas(site)
    known_titles = {t.lower() for t in CADENZA_PAGES}
    new_finds = [r for r in additional if r["title"].lower() not in known_titles]

    if new_finds:
        print(f"\nAdditional cadenza pages found ({len(new_finds)}):")
        for r in new_finds:
            print(f"  {r['title']}")

    return found


def download_cadenzas(site):
    """Download PDFs from known cadenza pages."""
    CADENZA_DIR.mkdir(parents=True, exist_ok=True)
    manifest = []

    for title in CADENZA_PAGES:
        print(f"\n--- {title} ---")
        page = site.pages[title]
        if not page.exists:
            print("  Page not found, skipping")
            time.sleep(CRAWL_DELAY)
            continue

        files = get_file_urls(site, title)
        pdf_files = [f for f in files if f["name"].lower().endswith(".pdf")]
        print(f"  Found {len(pdf_files)} PDF files")

        for f in pdf_files:
            safe_name = f["name"].replace("File:", "").replace("/", "_")
            dest = CADENZA_DIR / safe_name
            time.sleep(CRAWL_DELAY)
            success = download_file(f["url"], dest)
            if success:
                manifest.append({
                    "page": title,
                    "file": safe_name,
                    "url": f["url"],
                    "size": f["size"],
                })

    # Save manifest
    manifest_path = CADENZA_DIR / "manifest.json"
    with open(manifest_path, "w") as fp:
        json.dump(manifest, fp, indent=2)
    print(f"\nManifest saved to {manifest_path}")
    print(f"Total PDFs downloaded: {len(manifest)}")


def list_solo_violin(site):
    """List solo violin work pages and their available files."""
    print("Solo violin works for OMR (Tier 2):")
    print("=" * 60)

    for title in SOLO_VIOLIN_WORKS:
        page = site.pages[title]
        if not page.exists:
            print(f"\n  [NOT FOUND] {title}")
            time.sleep(CRAWL_DELAY)
            continue

        files = get_file_urls(site, title)
        pdfs = [f for f in files if f["name"].lower().endswith(".pdf")]
        print(f"\n  [FOUND] {title}")
        print(f"    {len(pdfs)} PDFs available")
        for f in pdfs[:5]:
            size_mb = f["size"] / 1024 / 1024
            print(f"      {f['name']} ({size_mb:.1f} MB)")
        if len(pdfs) > 5:
            print(f"      ... and {len(pdfs) - 5} more")

        time.sleep(CRAWL_DELAY)


def main():
    parser = argparse.ArgumentParser(description="IMSLP cadenza & solo violin enumeration")
    parser.add_argument("--list-cadenzas", action="store_true",
                        help="List known cadenza pages and check availability")
    parser.add_argument("--list-solo-violin", action="store_true",
                        help="List solo violin works and available files")
    parser.add_argument("--download-cadenzas", action="store_true",
                        help="Download cadenza PDFs from IMSLP")
    args = parser.parse_args()

    if not any([args.list_cadenzas, args.list_solo_violin, args.download_cadenzas]):
        parser.print_help()
        return

    print("Connecting to IMSLP...")
    site = get_imslp_site()
    print("Connected.\n")

    if args.list_cadenzas:
        list_cadenza_pages(site)

    if args.list_solo_violin:
        list_solo_violin(site)

    if args.download_cadenzas:
        download_cadenzas(site)


if __name__ == "__main__":
    main()
