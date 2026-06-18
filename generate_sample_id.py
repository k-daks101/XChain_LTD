"""Generate synthetic identity-document images for testing the KYC pipeline.

IMPORTANT: Every value in this file is fabricated. No real personal documents
or real personal data are used anywhere in this project. These images exist
only so the extraction pipeline has something realistic to read against.

Each generator returns a tuple of:
    (path_to_image, ground_truth_dict)

The ground-truth dict lets the unit tests assert exact extraction results
without hand-typing expected values.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

DEFAULT_OUTPUT_DIR = Path(__file__).parent / "sample_docs"

# Card geometry roughly matches the CR80 (ID-1) aspect ratio, scaled up so
# Tesseract has plenty of pixels to work with.
CARD_W, CARD_H = 1000, 640


def _font(size: int, bold: bool = False):
    """Load a TrueType font, trying common faces across platforms.

    On Windows ``arial.ttf`` resolves via the system Fonts directory; on Linux
    DejaVu is the usual default. If no TrueType face is found we fall back to
    PIL's built-in font *at the requested size* (Pillow >= 10.1) so the text
    stays large enough for reliable OCR. (The earlier version fell back to the
    tiny fixed-size bitmap font, which OCR on Windows could not read at all.)
    """
    candidates = (
        ["arialbd.ttf", "DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold
        else ["arial.ttf", "DejaVuSans.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1 has no size argument
        return ImageFont.load_default()


def _draw_card(
    path: Path,
    title: str,
    rows: list[tuple[str, str]],
    accent=(20, 60, 120),
    bg=(245, 247, 250),
) -> Path:
    """Render a simple 'Label: VALUE' ID card to ``path``.

    Real-world IDs vary wildly in layout; we deliberately use a clean
    'Label: VALUE' format so OCR is reliable and the tests are deterministic.
    The pipeline's parsing logic is still general (label aliases + regex),
    so it is not over-fitted to this exact template.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (CARD_W, CARD_H), color=bg)
    draw = ImageDraw.Draw(img)

    # Header band + title
    draw.rectangle([0, 0, CARD_W, 90], fill=accent)
    draw.text((30, 26), title, font=_font(34, bold=True), fill=(255, 255, 255))

    # Fake photo placeholder so the card looks like an ID, not a form.
    draw.rectangle([700, 140, 950, 470], outline=accent, width=3)
    draw.text((745, 285), "PHOTO", font=_font(28, bold=True), fill=(150, 150, 150))

    # Field rows
    y = 150
    label_font = _font(26, bold=True)
    value_font = _font(30)
    for label, value in rows:
        draw.text((40, y), f"{label}:", font=label_font, fill=(90, 90, 90))
        draw.text((40, y + 32), value, font=value_font, fill=(15, 15, 15))
        y += 92

    img.save(path)
    return path


def make_passport(output_dir: Path = DEFAULT_OUTPUT_DIR) -> tuple[Path, dict]:
    """Clean English passport with all six target fields present."""
    truth = {
        "full_name": "OWUSU AMA",
        "date_of_birth": "1998-03-12",
        "document_type": "passport",
        "document_number": "G1234567",
        "expiry_date": "2030-08-01",
        "issuing_country": "GHANA",
    }
    rows = [
        ("Surname / Given Names", "OWUSU AMA"),
        ("Date of Birth", "12 MAR 1998"),
        ("Passport No", "G1234567"),
        ("Date of Expiry", "01 AUG 2030"),
        ("Issuing Country", "GHANA"),
    ]
    path = _draw_card(
        output_dir / "sample_passport.png",
        "REPUBLIC OF GHANA - PASSPORT",
        rows,
    )
    return path, truth


def make_national_id_no_expiry(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
) -> tuple[Path, dict]:
    """National ID card that deliberately has NO expiry field.

    Used to prove the pipeline degrades gracefully on a missing field
    instead of crashing or inventing a value.
    """
    truth = {
        "full_name": "KOFI MENSAH",
        "date_of_birth": "1990-11-05",
        "document_type": "national id",
        "document_number": "GHA-0099-2211",
        "expiry_date": None,  # intentionally absent
        "issuing_country": "GHANA",
    }
    rows = [
        ("Full Name", "KOFI MENSAH"),
        ("Date of Birth", "05 NOV 1990"),
        ("National ID No", "GHA-0099-2211"),
        ("Issuing Country", "GHANA"),
    ]
    path = _draw_card(
        output_dir / "sample_national_id_no_expiry.png",
        "GHANA NATIONAL IDENTITY CARD",
        rows,
        accent=(20, 110, 70),
    )
    return path, truth


def make_french_id(output_dir: Path = DEFAULT_OUTPUT_DIR) -> tuple[Path, dict]:
    """National ID with French field labels (non-English document case)."""
    truth = {
        "full_name": "DIALLO FATOU",
        "date_of_birth": "1995-06-22",
        "document_type": "national id",
        "document_number": "SN-7788-4521",
        "expiry_date": "2032-01-15",
        "issuing_country": "SENEGAL",
    }
    rows = [
        ("Nom / Prenoms", "DIALLO FATOU"),
        ("Date de naissance", "22 JUIN 1995"),
        ("Numero", "SN-7788-4521"),
        ("Date d'expiration", "15 JANV 2032"),
        ("Nationalite", "SENEGAL"),
    ]
    path = _draw_card(
        output_dir / "sample_french_id.png",
        "CARTE NATIONALE D'IDENTITE",
        rows,
        accent=(120, 30, 40),
    )
    return path, truth


def make_all_samples(output_dir: Path = DEFAULT_OUTPUT_DIR) -> dict[str, tuple[Path, dict]]:
    """Generate every sample and return them keyed by a short name."""
    return {
        "passport": make_passport(output_dir),
        "national_id_no_expiry": make_national_id_no_expiry(output_dir),
        "french_id": make_french_id(output_dir),
    }


if __name__ == "__main__":
    results = make_all_samples()
    for name, (path, _truth) in results.items():
        print(f"  generated {name:<24} -> {path}")
