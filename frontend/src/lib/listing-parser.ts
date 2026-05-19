export interface ParsedListing {
  name: string;
  short_description: string;
  long_description: string;
  seo_keywords: string[];
}

/**
 * Parses the markdown output from the AI listing generator into structured
 * fields. The AI output uses `## HEADING` delimiters matching the backend's
 * `parse_ai_listing_output` logic.
 *
 * Sections expected (Turkish headings):
 *   ## BAŞLIK
 *   ## KISA AÇIKLAMA
 *   ## UZUN AÇIKLAMA
 *   ## SEO ETİKETLERİ
 *
 * SEO keywords are comma-separated; each token is trimmed, lowercased, and
 * spaces replaced with hyphens.
 */
export function parseListingOutput(raw: string): ParsedListing {
  // Split on "## " — first element before the first ## is preamble (ignore)
  const sections = raw.split(/^##\s+/m).slice(1);
  const map: Record<string, string> = {};

  for (const section of sections) {
    const newlineIdx = section.indexOf("\n");
    if (newlineIdx === -1) continue;
    const heading = section.slice(0, newlineIdx).trim().toLocaleUpperCase("tr-TR");
    const body = section.slice(newlineIdx + 1).trim();
    map[heading] = body;
  }

  const seoRaw = map["SEO ETİKETLERİ"] ?? map["SEO ETIKETLERI"] ?? "";
  // Toleranslı parse: hem virgül hem newline ile böl, satır başı bullet/numara temizle
  const seo_keywords = seoRaw
    .split(/[,\n]+/)
    .map((t) =>
      t
        .trim()
        .replace(/^[-*•\d.)]+\s*/, "")
        .trim()
        .toLowerCase()
        .replace(/\s+/g, "-"),
    )
    .filter((t) => t.length > 0 && t.length < 50);

  return {
    name: map["BAŞLIK"] ?? "",
    short_description: map["KISA AÇIKLAMA"] ?? "",
    long_description: map["UZUN AÇIKLAMA"] ?? "",
    seo_keywords,
  };
}
