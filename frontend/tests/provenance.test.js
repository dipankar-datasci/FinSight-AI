import test from "node:test";
import assert from "node:assert/strict";
import { datasetLabel, datasetNotice, getQuickBriefs, hasSecSource, sourceLabel } from "../src/provenance.js";
import { serializeRowsCsv } from "../src/format.js";

const company = (ticker, years) => ({ ticker, years: years.map((year) => ({ year })) });
const curated = [{ label: "Real prompt", tickers: ["AAPL", "MSFT"], years: [2024] }];

test("demo labels cannot imply genuine SEC sources", () => {
  assert.equal(datasetLabel("synthetic"), "Synthetic demo data");
  assert.match(datasetNotice("synthetic"), /Fictional/);
  assert.equal(sourceLabel("synthetic", "fact"), "Synthetic fact");
  assert.equal(sourceLabel("synthetic", "text"), "Fictional report text");
});

test("SEC labels retain genuine provenance", () => {
  assert.equal(sourceLabel("sec", "fact"), "XBRL fact");
  assert.equal(sourceLabel("sec", "text"), "10-K text");
});

test("unknown dataset is not treated as SEC or synthetic", () => {
  assert.equal(datasetLabel(undefined), "Unconfirmed dataset");
  assert.equal(sourceLabel(undefined, "fact"), "Financial record");
});

test("official links require SEC provenance and an official HTTPS host", () => {
  const url = "https://www.sec.gov/Archives/example";
  assert.ok(hasSecSource("sec", url));
  assert.ok(hasSecSource("sec", "https://data.sec.gov/api/example"));
  assert.equal(hasSecSource("synthetic", url), false);
  assert.equal(hasSecSource(undefined, url), false);
  assert.equal(hasSecSource("sec", "https://www.sec.gov.example.com/"), false);
  assert.equal(hasSecSource("sec", "http://www.sec.gov/"), false);
});

test("demo briefs reference actual demo companies and supported years", () => {
  const universe = { kind: "synthetic", companies: [company("ALP", [2023, 2024]), company("BRV", [2023])] };
  const prompts = getQuickBriefs(universe, curated);
  assert.ok(prompts.length > 0);
  assert.ok(prompts.every((p) => p.tickers.every((t) => t === "ALP") && p.years[0] === 2024));
  assert.ok(prompts.every((p) => !p.label.includes("AAPL")));
});

test("SEC curated prompts require every requested company-year pair", () => {
  const supported = { kind: "sec", companies: [company("AAPL", [2024]), company("MSFT", [2024])] };
  assert.deepEqual(getQuickBriefs(supported, curated), curated);
  const partial = { kind: "sec", companies: [company("AAPL", [2024]), company("MSFT", [2023])] };
  assert.ok(getQuickBriefs(partial, curated).every((p) => !p.tickers.includes("MSFT")));
});

test("empty snapshot has no suggested prompts", () => {
  assert.deepEqual(getQuickBriefs(null, curated), []);
});

test("CSV records retain their source snapshot and kind", () => {
  const csv = serializeRowsCsv([{ ticker: "ALP", value: "123", dataset_kind: "sec" }], {
    snapshot: "demo", kind: "synthetic"
  });
  assert.match(csv, /^snapshot,dataset_kind,ticker,/);
  assert.match(csv, /"demo","synthetic","ALP"/);
  assert.ok(!csv.includes('"sec"'));
});
