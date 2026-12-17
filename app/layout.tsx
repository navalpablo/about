import type { Metadata } from "next";
import "./globals.css";

const githubPagesBuild = process.env.GITHUB_PAGES === "true";
const siteBasePath = githubPagesBuild ? "/about" : "";
const canonicalUrl = "https://navalpablo.github.io/about/";

const description =
  "Consultant Neuroradiologist and Clinical Lead, Radiomics Research and Transformation Team at Hospital Universitari de Bellvitge. Coordinator of the SERAM AI Commission. Multiple sclerosis and neuro-oncology.";

export const metadata: Metadata = {
  metadataBase: new URL(canonicalUrl),
  title: {
    default: "Pablo Naval Baudín, MD",
    template: "%s · Pablo Naval Baudín",
  },
  description,
  authors: [{ name: "Pablo Naval Baudín" }],
  creator: "Pablo Naval Baudín",
  openGraph: {
    type: "website",
    url: canonicalUrl,
    title: "Pablo Naval Baudín, MD",
    description,
    siteName: "Pablo Naval Baudín",
  },
  icons: {
    icon: `${siteBasePath}/favicon.svg`,
    shortcut: `${siteBasePath}/favicon.svg`,
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
