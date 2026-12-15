#!/usr/bin/env python3
"""Add the ongoing HMS program directly below the PhD in Education.

Run from any directory with Python, PyMuPDF and the Carlito regular/bold
fonts installed. The original November PDF is deliberately kept intact.
The source hash prevents applying page coordinates to an unrelated version.
"""

from collections import Counter
from pathlib import Path
import hashlib
import json
import subprocess

import fitz


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "public/cv/Pablo_Naval_Baudin_CV_English_November_2026.pdf"
OUTPUT = ROOT / "public/cv/Pablo_Naval_Baudin_CV_English_December_2026.pdf"
SOURCE_BLOB = "91816835b48cc2e7407d2a7432b48f875ea88e8d"
PROGRAM_URL = "https://learn.hms.harvard.edu/programs/ai-driven-health-care-transformation-directed-learning-path"


def rgb(value):
    return tuple(((value >> shift) & 255) / 255 for shift in (16, 8, 0))


def font_path(pattern):
    path = subprocess.check_output(
        ["fc-match", "-f", "%{file}", pattern], text=True
    ).strip()
    if not Path(path).is_file() or "carlito" not in path.lower():
        raise RuntimeError(f"Install the Carlito font family: {pattern}")
    return path


def lines(document, ignore_month_labels=False):
    result = []
    for page in document:
        for line in page.get_text().splitlines():
            value = " ".join(line.split())
            if not value:
                continue
            if ignore_month_labels and value.startswith(
                ("CURRICULUM VITAE", "UPDATED ")
            ):
                continue
            # The user requested the shorter shared section heading.
            if value == "EDUCATION AND SPECIALIST TRAINING":
                value = "EDUCATION"
            result.append(value)
    return Counter(result)


def links(document):
    result = Counter()
    for index, page in enumerate(document):
        for link in page.get_links():
            result[(index, link["kind"], link.get("uri"), link.get("page"))] += 1
    return result


def retained_segment(document, page_number, top, bottom):
    """Keep vector content from one vertical band, with no hidden duplicates."""
    segment = fitz.open()
    segment.insert_pdf(document, from_page=page_number, to_page=page_number)
    width, height = segment[0].rect.width, segment[0].rect.height
    segment[0].add_redact_annot(fitz.Rect(0, 0, width, top), fill=False)
    segment[0].add_redact_annot(fitz.Rect(0, bottom, width, height), fill=False)
    segment[0].apply_redactions()
    return segment


def main():
    source_bytes = SOURCE.read_bytes()
    blob = hashlib.sha1(
        b"blob " + str(len(source_bytes)).encode() + b"\0" + source_bytes
    ).hexdigest()
    if blob != SOURCE_BLOB:
        raise RuntimeError("The source PDF changed; review its layout before editing.")

    original = fitz.open(SOURCE)
    document = fitz.open(SOURCE)
    assert len(document) == 5

    # The PhD stays on page 2 and HMS follows it directly. The three older
    # education entries move to page 3, before the existing medical degree.
    # Preserve the original vector content, spacing, and all hyperlink targets.
    width = original[2].rect.width
    prior_education = retained_segment(original, 1, 713, 790)
    page_three_body = retained_segment(original, 2, 40, 700)
    page_three_links = original[2].get_links()

    def origin_for(page_number, prefix):
        for block in original[page_number].get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    if span["text"].startswith(prefix):
                        return span["origin"]
        raise RuntimeError(f"Expected source text not found: {prefix}")

    residency_origin = origin_for(1, "May 2014")
    medicine_origin = origin_for(2, "September 2007")
    education_shift = medicine_origin[1] - residency_origin[1]
    body_shift = 72.6

    page = document[1]
    page.add_redact_annot(fitz.Rect(0, 713, width, 790), fill=False)
    page.apply_redactions()

    page = document[2]
    page.add_redact_annot(fitz.Rect(0, 40, width, 700), fill=False)
    page.apply_redactions()
    page.show_pdf_page(
        fitz.Rect(0, 713 + education_shift, width, 790 + education_shift),
        prior_education, 0, clip=fitz.Rect(0, 713, width, 790),
    )
    page.show_pdf_page(
        fitz.Rect(0, 40 + body_shift, width, 700 + body_shift),
        page_three_body, 0, clip=fitz.Rect(0, 40, width, 700),
    )
    for link in page_three_links:
        moved = {key: value for key, value in link.items() if key not in ("xref", "id")}
        moved["from"] = link["from"] + (0, body_shift, 0, body_shift)
        page.insert_link(moved)

    regular_path = font_path("Carlito:style=Regular")
    bold_path = font_path("Carlito:style=Bold")
    page = document[1]
    body = rgb(2106925)
    heading = rgb(1520205)
    blue = rgb(2846623)
    heading_box = page.search_for("EDUCATION AND SPECIALIST TRAINING")[0]
    heading_origin = origin_for(1, "EDUCATION AND SPECIALIST TRAINING")
    page.add_redact_annot(heading_box, fill=False)
    page.apply_redactions()
    page.insert_font(fontname="HMSRegular", fontfile=regular_path)
    page.insert_font(fontname="HMSBold", fontfile=bold_path)
    page.insert_text(
        heading_origin, "EDUCATION",
        fontsize=11, fontname="HMSBold", color=heading,
    )
    entry_baseline = residency_origin[1]
    page.insert_text(
        (57.8, entry_baseline), "•", fontsize=8.5,
        fontname="HMSRegular", color=blue,
    )
    title = "AI-Driven Health Care Transformation: Directed Learning Path"
    page.insert_text(
        (69.8, entry_baseline), title,
        fontsize=9, fontname="HMSBold", color=body,
    )
    content = [
        "Harvard Medical School · Executive Education · In progress",
        "10 December 2026–22 April 2027 (expected completion) · 18 weeks · Online",
        "Executive education program focused on AI implementation at scale, digital health strategy,",
        "governance, and organizational change management.",
    ]
    for offset, text in enumerate(content, start=1):
        page.insert_text(
            (69.8, entry_baseline + 11.3 * offset), text,
            fontsize=9, fontname="HMSRegular", color=body,
        )
    title_width = fitz.Font(fontfile=bold_path).text_length(title, fontsize=9)
    page.insert_link({
        "kind": fitz.LINK_URI,
        "from": fitz.Rect(69.8, entry_baseline - 9, 69.8 + title_width, entry_baseline + 3),
        "uri": PROGRAM_URL,
    })

    # Update only the document's edition labels; publication dates stay intact.
    for page in document:
        labels = []
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    if span["text"].startswith(("CURRICULUM VITAE", "UPDATED ")):
                        if "NOVEMBER 2026" in span["text"]:
                            labels.append(span)
        for span in labels:
            page.add_redact_annot(fitz.Rect(span["bbox"]), fill=(1, 1, 1))
        if labels:
            page.apply_redactions()
        for span in labels:
            text = span["text"].replace("NOVEMBER 2026", "DECEMBER 2026")
            text_width = fitz.get_text_length(text, fontname="helv", fontsize=7.5)
            page.insert_text(
                (span["bbox"][2] - text_width, span["origin"][1]), text,
                fontname="helv", fontsize=7.5, color=rgb(span["color"]),
            )

    metadata = dict(document.metadata)
    metadata["title"] = "Pablo Naval Baudín, MD - Curriculum Vitae (December 2026)"
    metadata["subject"] = "English curriculum vitae, updated December 2026"
    metadata["modDate"] = "D:20261212000000Z"
    document.del_xml_metadata()
    document.set_metadata(metadata)
    document.subset_fonts()
    document.save(OUTPUT, garbage=4, deflate=True)
    document.close()

    result = fitz.open(OUTPUT)
    missing_lines = lines(original, True) - lines(result, True)
    missing_links = links(original) - links(result)
    assert not missing_lines, dict(missing_lines)
    assert not missing_links, dict(missing_links)
    assert len(result) == len(original) == 5
    combined = " ".join(result[1].get_text(sort=True).split())
    for text in ["EDUCATION", title, *content]:
        assert " ".join(text.split()) in combined, text
    assert combined.index("PhD Candidate") < combined.index(title)
    assert not any("EXECUTIVE EDUCATION" in page.get_text() for page in result)
    assert len(result[1].get_links()) == len(original[1].get_links()) + 1
    assert len(result[2].get_links()) == len(original[2].get_links())
    print(json.dumps({
        "output": str(OUTPUT),
        "pages": len(result),
        "source_blob": blob,
        "original_nonempty_lines_preserved": sum(lines(original, True).values()) - 1,
        "renamed_heading": "EDUCATION AND SPECIALIST TRAINING -> EDUCATION",
        "original_links_preserved": sum(links(original).values()),
        "new_program_links": 1,
        "missing_lines": len(missing_lines),
        "missing_links": len(missing_links),
    }, indent=2))


if __name__ == "__main__":
    main()
