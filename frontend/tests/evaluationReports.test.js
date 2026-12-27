import test from "node:test";
import assert from "node:assert/strict";
import { challengeComparison, labelForReport } from "../src/evaluationReports.js";

const snapshot = "sec_five_fy22_24";
const common = {
  snapshot, dataset_kind: "sec", scoring_version: "strict-v2",
  case_sha256: "a".repeat(64), n: 30,
  manifest_sha256: "c".repeat(64), index_sha256: "d".repeat(64), facts_sha256: "e".repeat(64),
  backend: "rules", query_router: "semantic", reranker: "lexical",
};
const initial = {
  ...common, id: "archived_five_company_frozen_initial",
  benchmark_role: "frozen_challenge", task_success: 0.8,
};
const regression = {
  ...common, id: "archived_five_company_challenge_regression_final",
  benchmark_role: "development", task_success: 0.9667,
};

test("initial and post-fix scores are matched using actual report metadata", () => {
  assert.deepEqual(challengeComparison([regression, initial], snapshot, "sec"), { initial, regression });
});

test("local reports work without archives", () => {
  const localInitial = { ...initial, id: "portfolio_frozen_challenge_v1" };
  const localRegression = { ...regression, id: "portfolio_challenge_regression_v1" };
  assert.deepEqual(challengeComparison([localInitial, localRegression], snapshot, "sec"), {
    initial: localInitial, regression: localRegression,
  });
});

test("do not compare different case sets, different scopes, or different run roles", () => {
  for (const patch of [
    { case_sha256: "b".repeat(64) }, { case_sha256: null }, { n: 29 },
    { manifest_sha256: "f".repeat(64) }, { index_sha256: null }, { facts_sha256: "1".repeat(64) },
    { benchmark_role: "frozen_challenge" }, { dataset_kind: "synthetic" },
    { snapshot: "other" }, { scoring_version: "legacy" }, { backend: "ollama" },
    { query_router: "legacy" }, { reranker: "semantic" }, { task_success: null },
  ]) {
    assert.equal(challengeComparison([initial, { ...regression, ...patch }], snapshot, "sec"), null);
  }
});

test("missing counterpart or synthetic snapshot has no challenge comparison", () => {
  assert.equal(challengeComparison([initial], snapshot, "sec"), null);
  assert.equal(challengeComparison([initial, regression], "demo", "synthetic"), null);
});

test("initial and regression names cannot be mistaken for a single unseen score", () => {
  assert.match(labelForReport(initial.id), /Initial Run/);
  assert.match(labelForReport(regression.id), /Regression.*After Refinement/);
  assert.match(labelForReport("release_benchmark"), /Historical/);
  assert.doesNotMatch(labelForReport("release_benchmark"), /Current/);
});
