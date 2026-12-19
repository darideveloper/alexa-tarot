"""Download and resize the 78 Marseille card images.

One-off tool, not part of the runtime. It reads ``data/deck.json``, maps each
card to the Lequart 1890 scans curated in mixvlad/TarotCards, and writes 360 px
WebP files under ``static/cards/marsella``. ImageMagick's ``convert`` is required.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DECK = ROOT / "data" / "deck.json"
OUT = ROOT / "static" / "cards" / "marsella"
SOURCE = "https://raw.githubusercontent.com/mixvlad/TarotCards/main/tarot/marseille"
METADATA = f"{SOURCE}/metadata.json"
IMAGES = f"{SOURCE}/720px"

SUITS = {"bastos": "Wands", "copas": "Cups", "espadas": "Swords", "oros": "Pents"}
COURTS = {"sota": 12, "caballo": 11, "reina": 13, "rey": 14}

SOURCES = """# Card images

Source: Tarot de Marseille, Lequart (Paris, 1890).
Scans: Bibliotheque nationale de France / Gallica, via Wikimedia Commons.
License: Public domain.

Retrieved from https://github.com/mixvlad/TarotCards (tarot/marseille/720px),
which curates the Wikimedia Commons files. The 78 cards are resized to 360 px
wide and encoded as WebP.

Regenerate with:

    venv/bin/python utils/fetch_cards.py --force

Mapping: Batons/Bastos, Coupes/Copas, Epees/Espadas, Pieces/Oros.
Courts: J = valet (sota), H = cavalier (caballo), Q = reina, K = rey.
"""


def _metadata():
    response = requests.get(METADATA, timeout=60)
    response.raise_for_status()
    entries = response.json()["cards"]
    if len(entries) != 78:
        raise SystemExit(f"expected 78 cards in metadata, got {len(entries)}")
    for entry in entries:
        if entry.get("license") != "Public domain":
            raise SystemExit(f"unexpected license for {entry['card']}: {entry.get('license')}")
    return {entry["card"]: entry for entry in entries}


def _repo_name(card, metadata):
    if card["arcana"] == "mayor":
        prefix = f"{card['number']:02d}_"
        matches = [name for name in metadata if name.startswith(prefix)]
    else:
        suit = SUITS[card["suit"]]
        rank = card["rank"]
        number = COURTS.get(rank)
        if number is None:
            number = int(rank)
        matches = [f"{suit}{number:02d}.png"]
    if len(matches) != 1 or matches[0] not in metadata:
        raise SystemExit(f"no unique image for {card['name']}: {matches}")
    return matches[0]


def main(force=False):
    if not shutil.which("convert"):
        raise SystemExit("ImageMagick `convert` is required")
    deck = json.loads(DECK.read_text(encoding="utf-8"))
    if len(deck) != 78:
        raise SystemExit(f"expected 78 cards in deck.json, got {len(deck)}")
    metadata = _metadata()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "SOURCES.md").write_text(SOURCES, encoding="utf-8")

    for index, (slug, card) in enumerate(deck.items(), start=1):
        out = OUT / f"{slug}.webp"
        if out.exists() and not force:
            continue
        name = _repo_name(card, metadata)
        response = requests.get(f"{IMAGES}/{name}", timeout=60)
        response.raise_for_status()
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "card.png"
            source.write_bytes(response.content)
            subprocess.run(
                ["convert", str(source), "-resize", "360x", "-quality", "82", str(out)],
                check=True,
            )
        print(f"[{index:02d}/78] {slug} <- {name}", flush=True)

    print(f"wrote {len(list(OUT.glob('*.webp')))} images to {OUT}")


if __name__ == "__main__":
    main(force="--force" in sys.argv[1:])
