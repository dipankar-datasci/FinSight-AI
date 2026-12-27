// Source attribution comes from the active or saved snapshot, not the ticker,
// document formatting, filename, or active application tab.
export function datasetLabel(kind) {
  if (kind === "sec") return "Historical SEC data";
  if (kind === "synthetic") return "Synthetic demo data";
  return "Unconfirmed dataset";
}

export function datasetNotice(kind) {
  if (kind === "sec") return "Historical SEC filings, not live market data.";
  if (kind === "synthetic") return "Fictional companies, financial figures and reports for demonstration only. Not actual SEC filings.";
  return "Dataset provenance is unconfirmed. Do not treat these results as SEC-reported figures.";
}

export function sourceLabel(kind, evidenceKind) {
  if (kind === "sec") return evidenceKind === "fact" ? "XBRL fact" : "10-K text";
  if (kind === "synthetic") return evidenceKind === "fact" ? "Synthetic fact" : "Fictional report text";
  return evidenceKind === "fact" ? "Financial record" : "Source text";
}

export function hasSecSource(kind, url) {
  if (kind !== "sec" || typeof url !== "string") return false;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" && ["sec.gov", "www.sec.gov", "data.sec.gov"].includes(parsed.hostname);
  } catch {
    return false;
  }
}

// Preserve curated briefs only if every requested company/year pair exists
// in the active SEC snapshot. Otherwise build small valid snapshot-scoped prompts.
export function getQuickBriefs(universe, curated = []) {
  const companies = universe?.companies || [];
  const covers = (ticker, year) => companies.some(
    (c) => c.ticker === ticker && (c.years || []).some((y) => y.year === year)
  );
  const available = universe?.kind === "sec"
    ? curated.filter((b) => b.tickers.every((t) => b.years.every((y) => covers(t, y))))
    : [];
  if (available.length) return available;

  const years = companies.flatMap((c) => (c.years || []).map((y) => y.year));
  if (!years.length) return [];
  const year = Math.max(...years);
  const tickers = companies.filter((c) => covers(c.ticker, year)).map((c) => c.ticker);
  const first = tickers[0];
  const result = [
    { label: `What was revenue for ${first} in FY${year}?`, tickers: [first], years: [year] },
    { label: `What risks did ${first} disclose in FY${year}?`, tickers: [first], years: [year] },
  ];
  if (tickers.length > 1) {
    result.unshift({
      label: `Compare revenue for ${tickers[0]} and ${tickers[1]} in FY${year}.`,
      tickers: tickers.slice(0, 2),
      years: [year],
    });
  }
  return result;
}
