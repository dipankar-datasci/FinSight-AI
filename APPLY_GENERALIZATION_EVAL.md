# Fresh-question routing evaluation — General V2 (no source changes)

Extract directly into D:\FinSight-AI. All three files are new. No changes to existing source, snapshot, reports or router configuration are required. Review the 20 labels in configs/robustness/generalization_v1.jsonl before testing. Preserve the file unchanged during the first run.

## 1. Record the completed pilot and diagnosis

```powershell
if (-not (Select-String -Path DEVELOPMENT_JOURNAL.md -SimpleMatch "General query router V2 measured results and generalization decision" -Quiet)) {
    Get-Content docs/DEVELOPMENT_JOURNAL_GENERAL_ROUTER_V2_RESULTS.md -Raw | Add-Content DEVELOPMENT_JOURNAL.md -Encoding utf8
}
```

## 2. Run general V2 on the new cases

Keep the existing Qwen model, BGE index and source code unchanged. Run from the project root. Use a new output directory if the named directory exists.

```powershell
$env:FINSIGHT_QUERY_ROUTER="general"
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
$env:FINSIGHT_TOP_K="4"
python -m finsight routing-eval --snapshot sec_five_fy22_24 --router general --backend ollama --reranker lexical --cases configs/robustness/generalization_v1.jsonl --out reports/route_generalization_qwen_v2
```

Expect several minutes on the CPU; no index rebuild or new model download is intended. If the command is still running, allow it to complete rather than running another evaluation concurrently.

```powershell
Get-Content reports/route_generalization_qwen_v2/metrics.json
Get-Content reports/route_generalization_qwen_v2/failure_analysis.md
Get-Content reports/route_generalization_qwen_v2/run_config.json
```

Confirm the code hash in the run config is unchanged from the prior V2 pilot, and the new case hash is e0daeb46c2cbf8f910578a42bde6133389bc3b6807765233d8de1dd6b425d7f2 (line-ending changes can alter the case hash). Share those three outputs; save predictions for case-level review. No answer retrieval or SQL is executed by this benchmark. Do not modify the router after inspecting this set and then describe it as unseen.

## 3. Decision

The prior development gate was missed. This new run is diagnostic, not an automatic release approval. Aim for 18/20 strict with zero unsafe-ready and no wrongly accepted ready route. If results support further work, compare end-to-end on the fixed five-company benchmark and independently collected questions before any default change. If the results do not support general V2, do not iterate indefinitely on the same examples. Decide between a clearly scoped release and trying a more capable planner under a suitable compute budget. The semantic router's previously observed false-ready cases must remain disclosed. No need to run another semantic baseline now unless required for a direct comparison on this new set.
