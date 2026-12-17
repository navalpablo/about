import cv from "../data/cv.public.json";

export const canonicalUrl = "https://navalpablo.github.io/about/";
const personId = `${canonicalUrl}#person`;

// Keep dated appointments, honorary affiliations and society service distinct.
// The page displays these dates to year precision.
function affiliation(role: {
  id: string;
  title: string;
  organization: string;
  start_date?: string;
  end_date?: string;
  details?: string[];
  description?: string;
  evidence_url?: string;
  url?: string;
}) {
  const evidence = role.evidence_url ??
    (role.id === "role_seram_ai_commission_coordinator" ? role.url : undefined);
  return {
    "@type": "OrganizationRole",
    "@id": `${canonicalUrl}#${role.id}`,
    roleName: role.title,
    startDate: role.start_date?.slice(0, 4),
    endDate: role.end_date?.slice(0, 4),
    affiliation: { "@type": "Organization", name: role.organization },
    description: role.description ?? role.details?.join(" "),
    subjectOf: evidence ? { "@type": "WebPage", url: evidence } : undefined,
  };
}

export function profileSchema(projects = cv.projects) {
  const { person, contacts, profile } = cv;
  return {
    "@context": "https://schema.org",
    "@type": "ProfilePage",
    "@id": canonicalUrl,
    url: canonicalUrl,
    dateModified: cv.metadata.last_updated,
    headline: profile.headline,
    mainEntity: {
      "@type": "Person",
      "@id": personId,
      name: person.full_name,
      alternateName: person.professional_name,
      honorificSuffix: person.credentials,
      jobTitle: cv.appointments.filter(role => role.current && (
        role.id === "appt_idi_bellvitge_consultant" || role.id === "appt_bellvitge_radiomics_lead"
      )).map(role => role.title),
      description: profile.summary,
      url: canonicalUrl,
      sameAs: [contacts.orcid_url, contacts.google_scholar, contacts.linkedin, contacts.researchgate],
      knowsAbout: cv.research_lines.map(line => line.label),
      knowsLanguage: cv.languages.map(({ language }) => language),
      affiliation: [
        ...cv.appointments.map(affiliation),
        ...cv.leadership.filter(role => role.current).map(affiliation),
      ],
    },
    // Link each project to the person's own role, keeping the team claims separate.
    mentions: projects.map(project => ({
      "@type": "Project",
      "@id": `${canonicalUrl}#${project.id}`,
      name: project.title,
      url: project.url,
      description: project.description,
      member: {
        "@type": "OrganizationRole",
        roleName: project.role,
        member: { "@id": personId },
      },
    })),
    citation: cv.publications.map(p => ({
      "@type": "ScholarlyArticle",
      "@id": p.url,
      identifier: p.doi,
      url: p.url,
      author: { "@id": personId },
    })),
  };
}
