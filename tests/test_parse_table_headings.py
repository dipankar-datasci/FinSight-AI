"""Regression fixtures for 10-K Item labels and titles in layout tables."""
from finsight.parse import parse_document, table_item_heading, table_rows
from bs4 import BeautifulSoup

DOC = {
    "doc_id":"MOCK-TABLE-2024", "ticker":"MOCK", "company":"Mock Company",
    "fiscal_year":2024, "period_end":"2024-12-31",
    "accession":"MOCK-TABLE-2024", "source_url":"https://www.sec.gov/example.htm",
}

def heading(label, title):
    # One empty width-setting row, one populated heading row.
    return (f'<div><table><tr><td></td><td></td><td></td></tr>'
            f'<tr><td colspan="2"><span>{label}</span></td>'
            f'<td colspan="2"><span>{title}</span></td><td></td></tr></table></div>')

def test_layout_tables_define_sections_and_preserve_financial_tables():
    html = "<html><body>"
    html += '<table><tr><td>Item 1.</td><td><a href="#business">Business</a></td></tr></table>'
    html += '<table><tr><td>Item 1A.</td><td>Risk Factors</td><td>6</td></tr><tr><td>Item 8.</td><td>Financial Statements</td><td>30</td></tr></table>'
    html += heading("Item 1.", "Business")
    html += f'<div>{"Business operations and customers. "*20}</div>'
    html += heading("Item&#160;1A.", "Risk Factors")
    html += f'<div>{"Supplier disruption and inventory risks. "*20}</div>'
    html += heading("Item 1B.", "Unresolved Staff Comments")
    html += f'<div>{"Excluded staff comments. "*20}</div>'
    html += heading("Item 7.", "Management’s Discussion and Analysis")
    html += f'<div>{"Operating results and revenue trends. "*20}</div>'
    html += heading("Item 7A.", "Market Risk")
    html += f'<div>{"Excluded market risk statements. "*20}</div>'
    html += heading("Item 8.", "Financial Statements")
    html += f'<div>{"Consolidated income statements. "*20}</div>'
    html += '<table><tr><th>Metric</th><th>2024</th></tr><tr><td>Revenue</td><td>100</td></tr></table>'
    html += '<table><tr><td>Cash</td><td>32</td></tr></table>'
    html += heading("Item 9.", "Changes and Disagreements with Accountants")
    html += f'<div>{"Excluded accounting disclosures. "*20}</div></body></html>'
    chunks, report = parse_document(html,DOC)
    assert report["table_item_headings_detected"] == 7
    assert set(report["sections"]) == {"1","1a","7","8"}
    assert all(report["section_chunk_counts"][s]["text_chunks"] for s in ("1","1a","7","8"))
    assert report["section_chunk_counts"]["8"]["table_chunks"] == 3
    by_section = {s: " ".join(c["text"] for c in chunks if c["section"]==s) for s in ("1","1a","7","8")}
    assert "Business operations" in by_section["1"]
    assert "Supplier disruption" in by_section["1a"]
    assert "Operating results" in by_section["7"]
    assert "Revenue" in by_section["8"] and "Cash" in by_section["8"]
    assert not any("Excluded" in c["text"] for c in chunks)
    assert not report["quality_warnings"]
    assert len({c["chunk_id"] for c in chunks}) == len(chunks)

def test_navigation_and_data_tables_are_not_reclassified():
    tables = [
        '<table><tr><td>Item 1.</td><td><a href="#body">Business</a></td></tr></table>',
        '<table><tr><td>Item 1.</td><td>Business</td><td>3</td></tr></table>',
        '<table><tr><td>Item 1.</td><td>123</td></tr></table>',
        '<table><tr><td>Revenue</td><td>100</td></tr></table>',
        '<table><tr><td>Item 1.</td><td>Business</td></tr><tr><td>Item 1A.</td><td>Risk Factors</td></tr></table>',
        '<table><tr><td>Item 1.</td><td><table><tr><td>Business</td></tr></table></td></tr></table>',
    ]
    for html in tables:
        table = BeautifulSoup(html,"html.parser").find("table")
        assert table_item_heading(table,table_rows(table)) is None

def test_ordinary_text_headings_are_unchanged():
    html = f'<h2>Item 1. Business</h2><p>{"Normal business content. "*20}</p>'
    chunks, report = parse_document(html,DOC)
    assert report["table_item_headings_detected"] == 0
    assert chunks and all(c["section"]=="1" for c in chunks)
