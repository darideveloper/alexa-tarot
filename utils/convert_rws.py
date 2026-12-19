"""Convert the Rider-Waite-Smith scans to WebP cards under static/cards/rws.

One-off tool, not part of the runtime. It reads the source folder of JPG
scans, maps each file to its card slug and writes a 360 px-wide WebP. The paper
border is kept, as in the Marsella deck. Pillow is required.
"""

import argparse
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "cards" / "rws"
WIDTH = 360

MAJORS = [
    "loco", "mago", "sacerdotisa", "emperatriz", "emperador", "hierofante",
    "enamorados", "carro", "fuerza", "ermitano", "rueda",
    "justicia", "colgado", "muerte", "templanza", "diablo", "torre", "estrella",
    "luna", "sol", "juicio", "mundo",
]

NUMBERS = {
    "01": "as", "02": "dos", "03": "tres", "04": "cuatro", "05": "cinco",
    "06": "seis", "07": "siete", "08": "ocho", "09": "nueve", "10": "diez",
    "11": "sota", "12": "caballo", "13": "reina", "14": "rey",
}

RANKS = {
    "as": "01", "dos": "02", "tres": "03", "cuatro": "04", "cinco": "05",
    "seis": "06", "siete": "07", "ocho": "08", "nueve": "09", "diez": "10",
    "sota": "sota", "caballo": "caballo", "reina": "reina", "rey": "rey",
}

SUITS = ("bastos", "copas", "espadas", "oros")

SOURCES = """# Card images

Source: Rider-Waite-Smith tarot, 1909, by Pamela Colman Smith after A. E.
Waite.
Scans: Wikimedia Commons / Gallica.
License: Public domain.

The 78 cards are resized to 360 px wide and encoded as WebP, keeping the
scanned paper border.

Regenerate with:

    venv/bin/python utils/convert_rws.py <source folder>
"""


def slug_for(stem):
    """Map a source file stem to its card slug, or None when it is unknown."""
    if stem[:2].isdigit() and stem[2] == "-":
        index = int(stem[:2])
        return f"mayor-{index:02d}-{MAJORS[index]}"
    for suit in SUITS:
        prefix = f"{suit}-"
        if not stem.startswith(prefix):
            continue
        rest = stem[len(prefix):]
        number, _, _word = rest.partition("-")
        if number not in NUMBERS:
            continue
        rank = RANKS[NUMBERS[number]]
        return f"{suit}-{rank}"
    return None


def convert(folder, force=False):
    folder = Path(folder)
    files = sorted(folder.glob("*.jpg")) + sorted(folder.glob("*.jpeg")) + sorted(
        folder.glob("*.png")
    )
    if not files:
        raise SystemExit(f"no images in {folder}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "SOURCES.md").write_text(SOURCES, encoding="utf-8")
    written = []
    for source in files:
        slug = slug_for(source.stem)
        if slug is None:
            print(f"skip: {source.name} (no slug)")
            continue
        target = OUT / f"{slug}.webp"
        if target.exists() and not force:
            continue
        image = Image.open(source).convert("RGB")
        width, height = image.size
        if width != WIDTH:
            image = image.resize((WIDTH, round(height * WIDTH / width)), Image.LANCZOS)
        image.save(target, "WEBP", quality=82, method=5)
        written.append(slug)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", help="Carpeta con los JPG de origen.")
    parser.add_argument("--force", action="store_true", help="Reescribe los WebP.")
    options = parser.parse_args(argv)
    written = convert(options.folder, force=options.force)
    print(f"{len(written)} imágenes escritas en {OUT}")


if __name__ == "__main__":
    sys.exit(main())
