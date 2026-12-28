const REPORT_LABELS = {
  archived_five_company_challenge_regression_final: "SEC Challenge Regression (After Refinement)",
  portfolio_challenge_regression_v1: "SEC Challenge Regression (After Refinement)",
  archived_five_company_development_final: "SEC Development Benchmark (Final)",
  portfolio_real_rules_v5: "SEC Development Benchmark (Final)",
  archived_five_company_frozen_initial: "SEC Frozen Challenge (Initial Run)",
  portfolio_frozen_challenge_v1: "SEC Frozen Challenge (Initial Run)",
  portfolio_real_rules_v4: "SEC Development Benchmark (Strict Scoring)",
  portfolio_real_rules_v3: "SEC Development Benchmark (Earlier Scoring)",
  release_benchmark: "Release SEC Benchmark (Historical Scoring)",
  sec_five_benchmark_qwen_v2: "5-Company SEC Benchmark (v2)",
  sec_five_benchmark_qwen_v1: "5-Company SEC Benchmark (v1)",
  archived_five_company_v2: "Archived 5-Company Benchmark (v2)",
  archived_five_company_v1: "Archived 5-Company Benchmark (v1)",
  sec_test_semantic_v2_qwen: "3-Company Held-Out Evaluation (Hybrid)",
  sec_test_qwen3b_lexical_v2: "3-Company Held-Out Evaluation (Baseline)",
  sec_test_rules_lexical_v2: "3-Company Held-Out Evaluation (Deterministic)",
  sec_dev_rules_agentic_lexical: "3-Company Development Suite (Deterministic)",
  fixture_metrics: "Synthetic Fixture Smoke Benchmark",
  release_router_regression: "Release Query Generalization Regression",
  release_router_holdout: "Frozen Unseen Holdout Routing Suite",
  route_generalization_unified_qwen_v2: "Unseen Query Generalization (v2)",
  route_generalization_semantic_qwen: "Unseen Query Generalization (Pre-Audit)",
  route_generalization_qwen_v2: "Unseen Query Generalization (LLM-Only)",
  route_dev_unified_qwen: "Development Routing Suite (Unified)",
  route_challenge_unified_qwen: "Challenge Routing Suite (Unified)",
};

export function labelForReport(id) {
  return REPORT_LABELS[id] || id.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

// Compare only the same frozen questions, under the same retrieval settings.
// The regression is deliberately NOT labeled as unseen or independent.
export function challengeComparison(history, snapshot, kind) {
  if (kind !== "sec") return null;
  const hashKeys = ["case_sha256", "manifest_sha256", "index_sha256", "facts_sha256"];
  const find = (ids, role) => ids
    .map((id) => history.find((r) => r.id === id))
    .find((r) => r && r.snapshot === snapshot && r.dataset_kind === kind
      && r.benchmark_role === role && r.scoring_version === "strict-v2"
      && typeof r.task_success === "number" && Number.isFinite(r.task_success)
      && r.task_success >= 0 && r.task_success <= 1
      && hashKeys.every((key) => typeof r[key] === "string" && /^[a-f0-9]{64}$/i.test(r[key]))
      && Number.isInteger(r.n) && r.n > 0);
  const initial = find([
    "archived_five_company_frozen_initial", "portfolio_frozen_challenge_v1",
  ], "frozen_challenge");
  const regression = find([
    "archived_five_company_challenge_regression_final", "portfolio_challenge_regression_v1",
  ], "development");
  if (!initial || !regression || hashKeys.some((key) => initial[key] !== regression[key])
    || initial.n !== regression.n
    || !initial.backend || !initial.query_router || !initial.reranker
    || ["backend", "query_router", "reranker"].some((key) => initial[key] !== regression[key])) {
    return null;
  }
  return { initial, regression };
}
