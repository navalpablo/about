import assert from "node:assert/strict";
import { access, readFile } from "node:fs/promises";
import { setTimeout } from "node:timers/promises";

// Check the exported application, not merely whether a deployment returned 200.
// A branch-based Jekyll build can otherwise replace the CV with the README.
const [siteUrl, expectedBuild = process.env.GITHUB_SHA ?? "local"] = process.argv.slice(2);
const cv = JSON.parse(await readFile("data/cv.public.json", "utf8"));
const escapeHtml = (value) => value.replace(/[&<>"']/g, (character) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#x27;",
})[character]);

const pdfPath = "/cv/Pablo_Naval_Baudin_CV_English_December_2026.pdf";
const pdfBytes = await readFile("public" + pdfPath);
const sections = ["work", "leadership", "background", "research", "publications", "teaching",
  "talks", "courses", "recognition", "media", "contact"];

function verifyHtml(html) {
  assert.ok(html.includes(`data-cv-build="${expectedBuild}"`), "Expected CV build is not being served");
  assert.ok(html.includes('class="hero-summary"'), "CV application is missing");
  const ids = new Set([...html.matchAll(/\bid="([^"]+)"/g)].map((match) => match[1]));
  for (const [, id] of html.matchAll(/href="#([^"]+)"/g)) {
    assert.ok(ids.has(id), `Broken section link: #${id}`);
  }
  const menus = [...html.matchAll(/<nav\b[^>]*>([\s\S]*?)<\/nav>/g)];
  assert.equal(menus.length, 2);
  for (const [, nav] of menus) {
    assert.deepEqual([...nav.matchAll(/href="#([^"]+)"/g)].map(m => m[1]), sections);
  }
  assert.deepEqual([...ids].filter(id => sections.includes(id)), sections);
  assert.deepEqual([...html.matchAll(/class="section-number">(\d+)</g)].map(m => m[1]),
    ["01", "02", "03", "04", "05", "06", "07", "08"]);
  const downloads = [...html.matchAll(/<a\b[^>]*>/g)].filter(([tag]) => tag.includes('href="/about' + pdfPath + '"'));
  assert.equal(downloads.length, 2);
  for (const [tag] of downloads) assert.match(tag, /\sdownload[ =>]/);

  const profile = JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]);
  assert.equal(profile["@type"], "ProfilePage");
  assert.equal(profile.mainEntity["@type"], "Person");
  assert.equal(profile.mainEntity.name, cv.person.full_name);
  assert.equal(profile.mainEntity.description, cv.profile.summary);
  assert.ok(profile.mainEntity.sameAs.includes(cv.contacts.orcid_url));
  assert.equal(profile.mainEntity.hasCredential, undefined);
  const hero = html.slice(html.indexOf('class="hero shell"'), html.indexOf('class="section-index shell"'));
  for (const value of [cv.profile.headline, cv.profile.summary, "SERAM", "Bellvitge"]) {
    assert.ok(hero.includes(escapeHtml(value)));
  }
  assert.doesNotMatch(hero, /ImaginEM|IA-ICTUS|180 CT cases/i);
  const projects = [...html.matchAll(/<article\b[^>]*class="project-item"[^>]*id="([^"]+)"/g)].map(m => m[1]);
  assert.deepEqual(projects.slice(0, 4), ["project_ia_ictus", "project_mspredict", "project_rimlong", "project_imaginem"]);
  assert.deepEqual(profile.mentions.map(p => new URL(p["@id"]).hash.slice(1)), projects);
  assert.equal(projects.length, cv.projects.length);
  for (const role of profile.mainEntity.affiliation) assert.ok(ids.has(new URL(role["@id"]).hash.slice(1)));
  for (const entry of cv.projects) {
    const item = profile.mentions.find(p => p.name === entry.title);
    const start = html.indexOf('id="' + entry.id + '"');
    const card = html.slice(start, html.indexOf("</article>", start));
    assert.equal(item.member.roleName, entry.role);
    assert.equal(item.description, entry.description);
    for (const value of [item.name, item.member.roleName, item.description]) assert.ok(card.includes(escapeHtml(value)));
    if (item.url) assert.ok(card.includes(escapeHtml(item.url)));
  }
  assert.deepEqual(profile.citation.map(c => [c.url, c.identifier]), cv.publications.map(p => [p.url, p.doi]));
  assert.deepEqual(profile.mainEntity.knowsAbout, cv.research_lines.map(line => line.label));
  const focus = html.match(/class="research-focus">([\s\S]*?)<\/dl>/)[1];
  for (const { label, title } of cv.research_lines) {
    assert.ok(focus.includes(`<dt>${escapeHtml(label)}</dt><dd>${escapeHtml(title)}</dd>`));
  }
  assert.match(focus, /Neuro-oncology.*DSC.*Functional brain mapping.*fMRI.*diffusion tensor imaging/);
  const list = html.match(/class="record-archive bibliography">([\s\S]*?)<\/ol>/)[1];
  const rows = [...list.matchAll(/<li>([\s\S]*?)<\/li>/g)].map(m => m[1]);
  const groups = Object.groupBy(cv.publications, p => p.bibliography_number);
  assert.equal(rows.length, Object.keys(groups).length);
  assert.equal(new Set(cv.publications.map(p => p.doi)).size, cv.publications.length);
  for (const [i, row] of rows.entries()) {
    const records = groups[i + 1];
    const main = records.find(p => !p.edition || p.edition === "English");
    assert.ok(row.includes(escapeHtml(main.citation)));
    assert.deepEqual([...row.matchAll(/href="([^"]+)"/g)].map(m => m[1]),
      records.map(p => `https://doi.org/${p.doi}`));
  }
  const media = html.slice(html.indexOf('id="media"'), html.indexOf('id="contact"'));
  for (const item of cv.media) {
    for (const url of [item.url, item.source_url].filter(Boolean)) {
      assert.ok(media.includes(`href="${escapeHtml(url)}"`));
    }
  }

  const education = html.slice(html.indexOf('id="background"'), html.indexOf('id="research"')).replaceAll("<!-- -->", "");
  const entries = [cv.education[0], ...cv.executive_education, ...cv.education.slice(1)];
  assert.deepEqual([...education.matchAll(/<article id="([^"]+)"/g)].map(m => m[1]),
    ["edu_phd_ub", "executive-education", ...cv.education.slice(1).map(item => item.id)]);
  assert.deepEqual([...education.matchAll(/class="education-institution">([^<]+)</g)].map(m => m[1]),
    entries.map(item => escapeHtml(item.institution)));
  assert.deepEqual([...education.matchAll(/class="education-focus">([^<]+)</g)].map(m => m[1]),
    entries.map(item => escapeHtml(item.description)));
  assert.match(education, /Executive Education · In progress/);
  assert.match(education, /18 weeks · Online/);
  const [harvard] = cv.executive_education;
  assert.equal(harvard.title, "AI-Driven Health Care Transformation");
  assert.ok(education.includes("Vall d’Hebron University Hospital"));
  assert.match(education, /<article id="edu_medical_degree_uab">[^]*?<h3>Medical School<\/h3>/);
  const cards = [...education.matchAll(/<article [^>]+>([\s\S]*?)<\/article>/g)];
  assert.equal(cards.length, entries.length);
  for (const [, card] of cards) {
    assert.match(card, /^<p class="item-meta">[^]*?<\/p><div><h3>[^<]+<\/h3><p><strong class="education-institution">/);
    assert.doesNotMatch(card, /<a\b/);
  }
  assert.match(cards[1][1].split("</p>")[0], /10 December 2026.*22 April 2027.*expected completion/);
  assert.deepEqual([harvard.status, harvard.start_date, harvard.expected_end_date],
    ["in_progress", "2026-12-10", "2027-04-22"]);
  for (const item of [...cv.awards, ...cv.media]) assert.ok(html.includes(escapeHtml(item.award ?? item.title)));
  for (const paper of cv.publications.filter(p => p.selected)) assert.ok(html.includes(escapeHtml(paper.citation)));
  for (const appointment of cv.appointments) {
    assert.ok(html.includes(escapeHtml(appointment.organization)), `Clinical experience missing: ${appointment.organization}`);
  }
  for (const education of cv.education) {
    assert.ok(html.includes(escapeHtml(education.institution)), `Training missing: ${education.institution}`);
  }
  assert.ok(html.includes('<h2 id="background-title">Education</h2>'), "Shared Education heading missing");
  assert.doesNotMatch(html, /<h[1-6][^>]*>\s*Executive Education\s*<\/h[1-6]>/i, "Executive Education must be an entry type, not a separate category heading");
  const phdPosition = html.indexOf('id="edu_phd_ub"');
  const harvardPosition = html.indexOf('id="executive-education"');
  const residencyPosition = html.indexOf('id="edu_radiology_residency_bellvitge"');
  assert.ok(phdPosition >= 0 && harvardPosition > phdPosition && residencyPosition > harvardPosition, "Education order must be PhD, Harvard program, then residency");
  for (const program of cv.executive_education ?? []) {
    assert.ok(html.includes('<article id="executive-education"'), "Harvard must be an entry in the shared Education list");
    assert.ok(html.includes(escapeHtml(program.title)), `Executive education missing: ${program.title}`);
    assert.ok(html.includes(escapeHtml(program.institution)), `Executive education institution missing: ${program.institution}`);
    assert.ok(education.includes(`<h3>${escapeHtml(program.title)}</h3>`));
    assert.equal(program.url, undefined);
    if (program.status === "in_progress") {
      assert.ok(html.includes("In progress"), "Ongoing executive education must be labelled In progress");
      assert.ok(html.includes(`dateTime="${program.start_date}"`), "Executive education start date missing");
      assert.ok(html.includes(`dateTime="${program.expected_end_date}"`), "Executive education expected end date missing");
      assert.ok(html.includes("(expected completion)"), "Expected completion must not be presented as an awarded qualification");
    }
  }
  for (const role of cv.leadership) {
    assert.ok(html.includes(escapeHtml(role.title)), `Professional role missing: ${role.title}`);
    if (role.description) assert.ok(html.includes(escapeHtml(role.description)), `Role delivery missing: ${role.title}`);
  }
  assert.ok(html.indexOf('id="background"') < html.indexOf('id="publications"'), "Education must precede publications");
  for (const project of cv.projects) {
    assert.ok(html.includes(escapeHtml(project.title)), `Project missing: ${project.title}`);
    if (project.funding_eur) {
      const funding = new Intl.NumberFormat("en-GB", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(project.funding_eur);
      assert.ok(html.includes(funding), `Project funding missing: ${project.title}`);
    }
  }
  for (const activity of [...cv.talks, ...(cv.courses ?? [])]) {
    assert.ok(html.includes(escapeHtml(activity.title)), `Activity missing: ${activity.title}`);
    for (const evidence of activity.evidence ?? []) {
      const href = evidence.url.startsWith("/") ? `/about${evidence.url}` : evidence.url;
      assert.ok(html.includes(`href="${escapeHtml(href)}"`), `Supporting material link missing: ${activity.title}`);
    }
  }
  const stylesheets = [...html.matchAll(/<link\b[^>]*rel="stylesheet"[^>]*>/g)]
    .map(([tag]) => tag.match(/href="([^"]+)"/)?.[1]).filter(Boolean);
  assert.ok(stylesheets.length, "Compiled CSS is missing");
  return stylesheets;
}

if (!siteUrl) {
  const mirror = JSON.parse(await readFile("public/data/cv.public.json", "utf8"));
  assert.deepEqual(mirror, cv, "Public CV data is out of sync");
  const stylesheets = verifyHtml(await readFile("out/index.html", "utf8"));
  for (const href of stylesheets) {
    assert.ok(href.startsWith("/about/_next/"), `Wrong Pages asset path: ${href}`);
    await access(`out${href.slice("/about".length)}`);
  }
  await access("out/.nojekyll");
  assert.ok(pdfBytes.subarray(0, 5).toString() === "%PDF-");
  assert.ok(pdfBytes.equals(await readFile("out" + pdfPath)));
  for (const activity of [...cv.talks, ...(cv.courses ?? [])]) {
    for (const evidence of activity.evidence ?? []) {
      if (evidence.url.startsWith("/evidence/")) await access(`out${evidence.url}`);
    }
  }
  console.log("Static CV, navigation, CSS, public data and downloadable PDF verified.");
} else {
  let lastError;
  for (let attempt = 0; attempt < 12; attempt++) {
    try {
      const url = new URL(siteUrl);
      url.searchParams.set("build", expectedBuild);
      const response = await fetch(url, { signal: AbortSignal.timeout(15000) });
      assert.ok(response.ok, `Site returned HTTP ${response.status}`);
      const stylesheets = verifyHtml(await response.text());
      const css = await fetch(new URL(stylesheets[0], url), { signal: AbortSignal.timeout(15000) });
      assert.ok(css.ok && (css.headers.get("content-type") ?? "").includes("text/css"), "Published CSS is unavailable");
      const pdfUrl = new URL("/about" + pdfPath, url);
      pdfUrl.searchParams.set("build", expectedBuild);
      const pdf = await fetch(pdfUrl, { signal: AbortSignal.timeout(15000) });
      assert.ok(pdf.ok && pdf.headers.get("content-type")?.includes("application/pdf"));
      assert.ok(pdfBytes.equals(Buffer.from(await pdf.arrayBuffer())));
      console.log(`CV, stylesheet and PDF verified for ${expectedBuild}.`);
      process.exit(0);
    } catch (error) {
      lastError = error;
      if (attempt < 11) await setTimeout(10000);
    }
  }
  throw new Error(`Live CV verification failed. Ensure Settings → Pages → Source is GitHub Actions. ${lastError.message}`);
}
