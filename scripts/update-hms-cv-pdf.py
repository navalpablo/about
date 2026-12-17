#!/usr/bin/env python3
"""Build the English CV from the public profile and the archived publication record."""
import base64
from collections import Counter
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import subprocess
import unicodedata

import fitz
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "public/cv/Pablo_Naval_Baudin_CV_English_November_2026.pdf"
OUTPUT = ROOT / "public/cv/Pablo_Naval_Baudin_CV_English_December_2026.pdf"
CV = json.loads((ROOT / "data/cv.public.json").read_text(encoding="utf-8"))
HMS, = CV["executive_education"]
PROJECTS = {p["id"]: p for p in CV["projects"]}
ROLES = {r["id"]: r for r in CV["leadership"]}
TITLE = "Pablo Naval Baudín, MD - Curriculum Vitae (December 2026)"
DATES = "10 December 2026–22 April 2027 (expected completion)"


def font_css():
    for style, weight in [("Regular", 400), ("Bold", 700)]:
        path = subprocess.check_output(
            ["fc-match", "-f", "%{file}", f"Carlito:style={style}"], text=True
        )
        if "carlito" not in path.lower():
            raise RuntimeError(f"Install Carlito {style} before regenerating the CV")
        data = base64.b64encode(Path(path).read_bytes()).decode()
        yield f"""@font-face {{ font-family: Carlito; font-weight: {weight};
            src: url(data:font/ttf;base64,{data}) format("truetype") }}"""


def render_span(span, links):
    text = escape(span["text"], quote=False)
    if "Bold" in span["font"]:
        text = f"<strong>{text}</strong>"
    box = fitz.Rect(span["bbox"])
    centre = (box.tl + box.br) / 2
    for link in links:
        if centre in link["from"]:
            url = link.get("uri", "#selected")
            return f'<a href="{escape(url)}">{text}</a>'
    return text


def extract(page):
    links = page.get_links()
    return [["".join(render_span(s, links) for s in line["spans"]).strip()
             for line in block["lines"]] for block in page.get_text("dict")["blocks"]]


def join(lines):
    text = re.sub(r"-\n", "-", "\n".join(lines)).replace("\n", " ")
    return re.sub(r'(<a href="[^"]+">)([^<]+)</a> \1', r'\1\2 ', text)


def entry(lines, stacked=False):
    lines = lines.copy()
    if lines[0] == "•":
        lines.pop(0)
    elif lines[0].startswith("•"):
        lines[0] = lines[0][1:].lstrip()
    else:
        raise ValueError(f"Expected list item: {lines[0]}")
    if stacked:
        return f"<li>{lines[0]}<br>{join(lines[1:])}</li>"
    return f"<li>{join(lines)}</li>"


def entries(blocks, stacked=False):
    return "<ul>" + "".join(entry(b, stacked) for b in blocks) + "</ul>"


def linked(label, url):
    return f'<a href="{escape(url)}">{escape(label)}</a>'


def inline(lines):
    return f'<li>{lines[1]} · {join(lines[2:])}</li>'


def education(item, dates, title, details):
    return (f'<li><strong><span class="dates">{escape(dates)} · </span>{escape(title)}</strong><br>'
            f'<b class="institution">{escape(item["institution"])}</b> · {escape(details)}'
            f'<span class="focus">{escape(item["description"])}</span></li>')


def education_entries(awards, profile):
    assert (HMS["start_date"], HMS["expected_end_date"], HMS["status"],
            HMS["duration_weeks"], HMS["format"]) == (
                "2026-12-10", "2027-04-22", "in_progress", 18, "Online")
    for item, lines in zip(CV["education"], [*awards[26:30], profile[2]], strict=True):
        dates = re.sub("<[^>]+>", "", lines[1]).split(" · ", 1)[0]
        yield education(item, dates, item["qualification"], item["location"])
        if item["id"] == "edu_phd_ub":
            yield education(HMS, DATES, HMS["title"], "Executive Education · In progress · 18 weeks · Online")


def project(key, dates, context, description):
    item = PROJECTS["project_" + key]
    name = linked(item["title"], item["url"]) if item.get("url") else escape(item["title"])
    return (f'<li><strong>{dates} · {name}</strong><br>'
            f'{escape(item["role"])} · {escape(context)}<br>{escape(description)}</li>')


def project_sections():
    stroke = PROJECTS["project_ia_ictus"]
    predict = PROJECTS["project_mspredict"]
    rim = PROJECTS["project_rimlong"]
    ms = PROJECTS["project_imaginem"]
    amn = PROJECTS["project_amn_dimethyl_fumarate"]
    first = (
        project("ia_ictus", "June 2026", "Internal IDI project", stroke["description"])
        + project("mspredict", "2024–2026",
                  f'IDIBELL · {predict["call"]} · {predict["funder"]} · {predict["reference"]} · €{predict["funding_eur"]:,}',
                  "Lead development of a machine learning tool to predict MS disability progression from clinical, laboratory and MRI data.")
        + f'<li><strong>2026 · {escape(rim["title"])}</strong><br>'
        f'{escape(rim["role"])} · {escape(rim["call"])} · €{rim["funding_eur"]:,} · Longitudinal MRI study of treatment and disease course.</li>'
    )
    second = (
        f'<li><strong>2024–Present · {linked(ms["title"], ms["url"])}</strong><br>'
        f'{escape(ms["role"])} · Bellvitge Radiology and Neurology · Pilot of AI-assisted review of 89 MRI pairs.</li>'
        + project("amn_dimethyl_fumarate", "2022–2025",
                  f'ISCIII funding €{amn["funding_eur"]:,} · Instituto de Salud Carlos III · {amn["reference"]} · PI {amn["principal_investigator"]}',
                  "Multicentre placebo-controlled phase IIb/III trial of dimethyl fumarate · Diffusion tractography and MR spectroscopy.")
    )
    return first, second


def research_focus():
    rows = (f'<li><strong>{escape(line["label"])}</strong> · {escape(line["title"])}</li>'
            for line in CV["research_lines"] if line["id"] != "research_line_clinical_ai")
    return '<ul class="focus-list">' + "".join(rows) + '</ul>'


MEDIA = {item["id"].removeprefix("media_"): item for item in CV["media"]}


def media_links():
    def outlet(key, label=None):
        record = MEDIA[key]
        return linked(label or record["outlet"], record.get("source_url", record["url"]))

    return f"""<ul class="press">
        <li><strong>2025 · Featured project lead, "Can AI Predict the Course of Multiple Sclerosis?"</strong> ·
        {outlet("lavanguardia_ai_ms_2025")} · 10 March 2025</li>
        <li><strong>2024 · Television interview on radiomics and clinical AI implementation</strong> ·
        {outlet("lhospitalet_interview_2024")}, L'Entrevista de l'Informatiu · 31 October 2024</li>
        <li><strong>2024 · National television and radio coverage of AI implementation in multiple sclerosis imaging</strong> ·
        {outlet("telecinco_ai_ms_2024")} · 9 September 2024 · {outlet("ondacero_ai_ms_2024")}, La Brúixola · September 2024</li>
        <li><strong>2023 · Media coverage of clinical AI, radiomics and multiple sclerosis imaging biomarkers</strong> ·
        {outlet("tv3_radiomics_2023")} and {outlet("lavanguardia_radiomics_2023")} · 20 February ·
        {outlet("catalunya_radio_ai_2023")} · 4 March · {outlet("lavanguardia_t1_dark_rim_2023")} · 16 August ·
        {outlet("redaccionmedica_ms_standardize_2023")} · 11 September</li>
        </ul>"""


def references():
    groups = {}
    for paper in CV["publications"]:
        assert paper["url"] == "https://doi.org/" + paper["doi"]
        groups.setdefault(paper["bibliography_number"], []).append(paper)
    assert sorted(groups) == list(range(1, len(groups) + 1))
    return dict(sorted(groups.items()))


def bibliography(start, stop):
    groups = references()
    result = []
    last_year = None
    for number in range(start, stop):
        records = groups[number]
        primary = next(p for p in records if p.get("edition", "English") == "English")
        year = primary["year"]
        if year != last_year:
            suffix = " (continued)" if number > 1 and groups[number - 1][0]["year"] == year else ""
            result.append(f"<h3>{year}{suffix}</h3>")
            last_year = year
        citation = re.sub(r"Naval[- ]Baud[ií]n P|Naval P\b", r"<strong>\g<0></strong>",
                          escape(primary["citation"], quote=False))
        if primary.get("published_online") == "2026-11":
            citation += " (published online November 2026)"
        if primary.get("author_note") == "Joint first authors":
            citation += ' <span class="byline">· <strong>*Joint first co-authors</strong></span>'
        for record in records:
            label = f'{record["edition"]} edition DOI' if "edition" in record else "DOI"
            link = linked(label, record["url"])
            citation += f' <span class="doi">· {link}</span>'
        result.append(f'<p class="citation" data-ref="{number}">{number}. {citation}</p>')
    return "".join(result)


def selected_articles(blocks):
    return "".join(f'<p class="citation">{join(lines)}</p>' for lines in blocks)


def pages(source):
    work, awards, profile, papers, annex = map(extract, source)
    first, second = project_sections()
    medical_school = next(item for item in CV["education"] if item["id"] == "edu_medical_degree_uab")
    honours = join(profile[2][2:]).split("; honours in ", 1)[1]
    commission = ROLES["role_seram_ai_commission_coordinator"]
    congress = ROLES["role_seram_2026_congress_leadership"]
    yield f"""
        <h1>{join(work[1])}</h1>
        <div class="role"><strong>{escape(CV["profile"]["headline"])}</strong></div>
        <p class="contact">{'<br>'.join(work[2])}</p>
        <p class="intro">{escape(CV["profile"]["summary"])}</p>
        <h2>{join(work[4])}</h2>
        <ul>{entry([work[5][0], work[5][1] + " · Presurgical mapping with functional MRI and tractography", *work[5][2:]], True)}
        {entry(work[7], True)}
        {entry([*work[6][:2], work[6][2] + " · Clinical trial MRI reporting using RANO and RECIST response criteria."], True)}
        {entry(work[8], True)}{entry(work[9], True)}</ul>
        <h3>{join(work[10])}</h3>
        <ul>{inline(work[11])}</ul>
        <h2>{join(work[12])}</h2>
        <ul class="leadership">
        <li>{work[13][1]} · {linked(work[13][2], commission["url"])}<br>
        Coordinate AI training for radiologists, guidance on clinical adoption and collaboration with researchers and industry.</li>
        <li>{work[14][1]}<br>{join(work[14][2:])}<br>{escape(congress["description"])}</li>
        {inline(work[15])}{entry(work[16], True)}{entry(work[17], True)}</ul>
        <h2>EDUCATION</h2>
        <ul class="education">{''.join(education_entries(awards, profile))}</ul>"""
    yield f"""
        <h2>{join(work[18])}</h2>
        {entries(work[20:30], True)}
        <h2>{join(awards[2])}</h2>
        <ul>{''.join(entry(b) for b in awards[3:16])}
        <li><strong>2007–2013 · {escape(medical_school["qualification"])}</strong> · Universitat Autònoma de Barcelona · Honours in {honours}</li></ul>
        <h2>{join(awards[16])}</h2>
        <ul>{first}</ul>"""
    stats = CV["scientific_profile"]
    assert stats["publications_as_of"] == stats["google_scholar_as_of"] == "2026-09"
    indices = stats["h_index"]
    metrics = ["•", f'<strong>{stats["medline_indexed_publications"]} MEDLINE-indexed publications</strong> '
               f'(September 2026) · {profile[33][1]}',
               f'h-index · Web of Science {indices["web_of_science"]} and Scopus {indices["scopus"]} (June 2026) · '
               f'Google Scholar {indices["google_scholar"]} (September 2026)']
    yield f"""
        <h2>SELECTED PROJECTS (CONTINUED)</h2>
        <ul>{second}{entry([*awards[20][:2], awards[20][2] + "<br>" + join(awards[20][3:])], True)}</ul>
        <h2>{join(awards[21])}</h2>
        {research_focus()}
        <h2>{join(profile[3])}</h2>
        <p>{join(profile[4])}</p>
        {entries(profile[5:7], True)}
        <h3>{join(profile[7])}</h3>
        {entries(profile[8:12], True)}
        <h2>{join(profile[12])}</h2>
        {entries([metrics, profile[14]], True)}
        <h2>{join(profile[15])}</h2>
        {entries(profile[16:17])}
        <h2>{join(profile[17])}</h2>
        {entries(profile[18:25])}
        <h2>{join(profile[25])}</h2>
        {media_links()}
        <h2>{join(profile[30])}</h2>
        <p>{join(profile[31])}</p>"""
    yield f"""
        <h2 id="selected">{join(papers[3])}</h2>
        {selected_articles(papers[4:10])}
        <h2>{join(papers[10])}</h2>
        {bibliography(1, 16)}"""
    yield f"""
        <h2>{join(annex[3])}</h2>
        {bibliography(16, len(references()) + 1)}"""


def html_document(source):
    sheets = list(pages(source))
    css = Path(__file__).with_name("cv-print.css").read_text(encoding="utf-8")
    html = [f'<!doctype html><html lang="en-GB"><meta charset="utf-8"><title>{TITLE}</title>',
            f'<style>{"".join(font_css())}{css}</style><body>']
    for number, body in enumerate(sheets, 1):
        header = "UPDATED DECEMBER 2026" if number == 1 else (
            "<strong>PABLO NAVAL BAUDÍN</strong> CURRICULUM VITAE · DECEMBER 2026")
        html.append(f"""<section class="page-{number}"><header>{header}</header>
            <article>{body}</article><footer>Page {number} of {len(sheets)}</footer></section>""")
    return "".join(html) + "</body></html>"


def print_pdf(html):
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH")) as browser:
            tab = browser.new_page()
            tab.emulate_media(media="print")
            tab.set_content(html)
            tab.evaluate("document.fonts.ready")
            for i, sheet in enumerate(tab.locator("section").all(), 1):
                space = sheet.evaluate("""s => s.querySelector('footer').getBoundingClientRect().top
                    - s.querySelector('article').getBoundingClientRect().bottom""")
                if space < 12:
                    raise RuntimeError(f"Review pagination on page {i}: footer clearance {space:.1f}px")
            gaps = tab.locator(".page-1 li + li").evaluate_all("""items => items.map(item =>
                item.getBoundingClientRect().top - item.previousElementSibling.getBoundingClientRect().bottom
            )""")
            assert gaps and min(gaps) > 0 and max(gaps) - min(gaps) < 0.1
            styles = tab.locator(".education li > strong").evaluate_all("""els => els.map(el => {
                const s = getComputedStyle(el);
                return [s.color, s.fontWeight, s.fontSize, s.textDecorationLine];
            })""")
            assert len(styles) == 6 and all(style == styles[0] for style in styles)
            assert tab.locator(".education a").count() == 0
            assert tab.locator(".education strong > .dates:first-child").count() == 6
            assert tab.locator(".education strong").evaluate_all("els => els.every(e => e.getClientRects().length === 1)")
            for focus in tab.locator(".education .focus").all():
                assert focus.evaluate("e => e.offsetHeight < 1.5 * parseFloat(getComputedStyle(e).lineHeight)")
            targets = tab.locator("[data-ref]").evaluate_all("""rows => rows.map(row =>
                Array.from(row.querySelectorAll("a"), link => link.getAttribute("href"))
            )""")
            assert targets == [[p["url"] for p in records] for records in references().values()]
            text = tab.locator("body").inner_text()
            return text, tab.pdf(prefer_css_page_size=True, print_background=True, tagged=True, outline=True)


def normalized(text):
    return "".join(unicodedata.normalize("NFKC", text.replace("•", "")).split())


def verify(source, result, text):
    raw = [normalized(p.get_text()) for p in result]
    combined = "".join(raw)
    assert len(result) == 5
    assert Counter(normalized(text)) == Counter(combined)
    sequence = ["CURRENT APPOINTMENTS", "Previous Appointment", "LEADERSHIP AND INSTITUTIONAL ROLES",
                "EDUCATION", "PhD Candidate", DATES, HMS["title"], HMS["institution"],
                "Executive Education · In progress", "18 weeks · Online", HMS["description"],
                "Radiology Residency and Specialist Training", "Visiting Rotation in Neuroradiology",
                "Medical Elective", "June 2013 · Medical School"]
    assert normalized("2007–2013 · Medical School") in raw[1]
    cursor = 0
    for item in sequence:
        cursor = raw[0].index(normalized(item), cursor) + len(normalized(item))
    assert combined.count("ExecutiveEducation") == combined.count("PhDCandidate") == 1
    heading = result[0].search_for("EDUCATION")[0]
    assert heading.y0 < result[0].rect.height * 0.59
    spans = [s for b in result[0].get_text("dict")["blocks"] for l in b["lines"] for s in l["spans"]]
    for item in [*CV["education"], HMS]:
        assert raw[0].count(normalized(item["description"])) == 1
        name = item["institution"]
        assert any(name in s["text"] and "Bold" in s["font"] and s["size"] < 10 for s in spans), name
    assert "180CTcases" not in raw[0] and combined.count("180CTcases") == 1
    assert "180CTcases" in combined.split("IA-ICTUS:", 1)[1].split("MSPredict:", 1)[0]
    assert "89MRIpairs" in combined and "€817,000" in combined
    assert "Selectedpeer-reviewedarticles" in raw[3] and "Publicationlist(continued)" in raw[4]
    assert any(a.get("page") == 3 for a in result[2].get_links())
    assert any(t[1] == "EDUCATION" and t[2] == 1 for t in result.get_toc())
    def urls(doc):
        return Counter(a["uri"] for p in doc for a in p.get_links() if "uri" in a)
    expected = urls(source) + Counter([ROLES["role_seram_ai_commission_coordinator"]["url"]])
    expected.update(PROJECTS["project_" + key]["url"] for key in ("mspredict", "imaginem", "amn_dimethyl_fumarate"))
    press = {item.get("source_url", item["url"]) for item in CV["media"] if 2023 <= int(item["date"][:4]) <= 2025}
    articles = {item["url"] for item in CV["publications"]}
    assert len(articles) == len(CV["publications"])
    assert press.issubset({a.get("uri") for a in result[2].get_links()})
    assert not expected - urls(result) and expected.keys() | press | articles == urls(result).keys()
    assert "Braintumoursurgicalplanning" not in raw[2]
    for term in ("Neuro-oncology", "(DSC) perfusion MRI", "Functional brain mapping", "fMRI", "diffusion tensor imaging (DTI)"):
        assert normalized(term) in raw[2]
    doi_links = []
    for page in list(result)[3:]:
        for link in page.get_links():
            if "doi.org/" not in link.get("uri", ""):
                continue
            box = link["from"] + (-1, -2, 1, 2)
            if "DOI" in page.get_textbox(box):
                doi_links.append(link["uri"])
    assert doi_links == [item["url"] for group in references().values() for item in group]
    for i, page in enumerate(result):
        assert f"Page{i+1}of{len(result)}" in raw[i]
        assert all(page.rect.contains(fitz.Rect(w[:4])) for w in page.get_text("words"))


def main():
    data = SOURCE.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if blob != "91816835b48cc2e7407d2a7432b48f875ea88e8d":
        raise RuntimeError("The archived PDF changed. Review source paragraphs before regenerating.")
    source = fitz.open(SOURCE)
    text, pdf = print_pdf(html_document(source))
    document = fitz.open(stream=pdf, filetype="pdf")
    document.set_metadata({
        "title": TITLE, "author": CV["person"]["full_name"],
        "subject": "Consultant Neuroradiologist and Clinical Lead at Bellvitge. Coordinator of the SERAM AI Commission.",
        "keywords": "neuroradiology, multiple sclerosis, neuro-oncology, clinical AI validation, radiomics, medical imaging, clinical research",
        "modDate": "D:20261217000000Z", "creationDate": "D:20261217000000Z",
    })
    content = document.tobytes(garbage=4, deflate=True)
    verify(source, fitz.open(stream=content, filetype="pdf"), text)
    OUTPUT.write_bytes(content)


if __name__ == "__main__":
    main()
