"""Recreate the revised workflow figure from page 4 of the submitted PDF."""
import argparse
from pathlib import Path

import pymupdf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submitted_pdf", type=Path)
    args = parser.parse_args()
    target = Path(__file__).resolve().parent / "manuscript/Figures/overview_recomputed.pdf"
    clip = pymupdf.Rect(112, 98, 506, 237)
    with pymupdf.open(args.submitted_pdf) as source, pymupdf.open() as output:
        page = output.new_page(width=clip.width, height=clip.height)
        page.show_pdf_page(page.rect, source, 3, clip=clip)
        page.draw_rect(pymupdf.Rect(179.8, 216.1, 252.0, 226.9) - (clip.x0, clip.y0, clip.x0, clip.y0),
                       color=None, fill=(0.94, 0.95, 0.97))
        for text, x, y in [
            ("Bundled", 183, 220.9), ("Separate", 223, 220.9),
            ("Cloud API", 183, 226), ("Configurable", 223, 226),
        ]:
            page.insert_text((x - clip.x0, y - clip.y0), text, fontname="tiro",
                             fontsize=5.1, color=(0.11, 0.15, 0.22))
        output.save(target)


if __name__ == "__main__":
    main()

