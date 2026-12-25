"""Regression tests for repeated Item page headers in SEC HTML filings."""
from finsight.parse import ITEM, parse_document

DOC = {
    "doc_id":"MOCK-2024", "ticker":"MOCK", "company":"Mock Company",
    "fiscal_year":2024, "period_end":"2024-06-30",
    "accession":"MOCK-2024", "source_url":"https://www.sec.gov/example.htm",
}

def test_repeated_item_page_headers_do_not_truncate_sections():
    business_first = "First business page describes cloud computing. " * 8
    business_second = "Second business page describes software subscriptions. " * 8
    risk_first = "First risk page describes supplier disruptions. " * 8
    risk_second = "Second risk page describes regulatory uncertainty. " * 8
    html = f"""<html><body>
    <p>ITEM 1. B USINESS</p><p>{business_first}</p>
    <p>3</p><div><p>PART I</p><p>Item 1</p></div><p>{business_second}</p>
    <p>4</p><div><p>PART I</p><p>Item 1A</p></div>
    <p>ITEM 1A. RIS K FACTORS</p><p>{risk_first}</p>
    <p>5</p><div><p>PART I</p><p>Item 1A</p></div><p>{risk_second}</p>
    <p>6</p><div><p>PART I</p><p>Item 1B, 1C</p></div>
    <p>ITEM 1B. Unresolved Staff Comments</p><p>Not applicable.</p>
    <p>Item 7. Management's Discussion and Analysis</p><p>{'Operating results. '*20}</p>
    <p>Item 8. Financial Statements</p><p>Statements of income</p>
    <table><tr><th>Metric</th><th>2024</th></tr><tr><td>Revenue</td><td>100</td></tr></table>
    <p>7</p><div><p>PAR T II</p><p>Item 8</p></div>
    <p>Cash flows</p><table><tr><th>Metric</th><th>2024</th></tr><tr><td>Cash flow</td><td>25</td></tr></table>
    <p>Item 9. Changes</p><p>{'Excluded section. '*20}</p>
    </body></html>"""
    chunks,report=parse_document(html,DOC,chunk_words=40,overlap=8)
    sections={s: " ".join(c["text"] for c in chunks if c["section"]==s) for s in ("1","1a","7","8")}
    assert "First business page" in sections["1"] and "Second business page" in sections["1"]
    assert "First risk page" in sections["1a"] and "Second risk page" in sections["1a"]
    assert "Revenue" in sections["8"] and "Cash flow" in sections["8"]
    assert "Not applicable" not in sections["1a"] and "Excluded section" not in sections["8"]
    assert report["page_header_blocks_ignored"]==15
    assert report["section_chunk_counts"]["8"]["table_chunks"]==4
    assert not report["quality_warnings"]
    assert len({c["chunk_id"] for c in chunks})==len(chunks)

def test_standalone_item_heading_remains_valid_and_item_10_is_not_item_1():
    html = "<p>Item 1</p><p>" + "Bare heading with relevant content. "*10 + "</p><p>Item 10. Directors</p><p>" + "Unrelated director information. "*10 + "</p>"
    chunks,report=parse_document(html,DOC)
    assert chunks and all(c["section"]=="1" for c in chunks)
    assert not any("Unrelated director" in c["text"] for c in chunks)
    assert ITEM.match("Item 10. Directors").group(1)=="10"
    assert ITEM.match("Item 12. Ownership").group(1)=="12"
    assert report["page_header_blocks_ignored"]==0
    assert report["quality_warnings"]
