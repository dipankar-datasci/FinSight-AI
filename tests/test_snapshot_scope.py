from finsight.agent import company_aliases, scope_for
from finsight.schemas import Query


def test_scope_uses_company_identity_from_loaded_snapshot():
    manifest={"documents":[{"ticker":"NVDA","company":"NVIDIA Corporation","fiscal_year":2024}]}
    aliases=company_aliases(manifest)
    query=Query(question="What was NVIDIA's revenue in FY2024?",tickers=[],fiscal_years=[])

    tickers,years,error=scope_for(query,manifest,aliases)

    assert (tickers,years,error)==(["NVDA"],[2024],"")
