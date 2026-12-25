"""Generate fictional annual filings + XBRL JSON for repeatable offline integration testing."""
from datetime import date
from pathlib import Path
from html import escape
from .common import dump,now,sha,checked_snapshot
from .facts import METRICS,normalize_snapshot
from .parse import parse_snapshot

COMPANIES={"ALP":"Alpine Example Devices","BRV":"Bravura Example Software","CRN":"Crown Example Networks"}
TOPICS={
 "ALP":("Our supply chain depends on a limited number of specialized component suppliers. Interruptions at these suppliers could delay device shipments.",
        "Our supply chain depends on specialized suppliers. We are diversifying component sources, but capacity constraints could still delay shipments."),
 "BRV":("Our cybersecurity risks include service disruptions and unauthorized access to customer data. We maintain monitoring and access controls.",
        "Our cybersecurity risks include service disruptions and unauthorized access to customer data. Expansion of cloud services increases exposure to sophisticated threats."),
 "CRN":("Regulatory requirements in multiple jurisdictions may increase compliance costs. Changes in licensing rules could affect our network expansion.",
        "New regulatory reporting requirements may increase compliance costs. Changes in licensing rules could affect our network expansion.")
}
def demo_values(i,y):
    n=y-2022; rev=(100+40*i+10*n+2*i*n)*1_000_000
    return {"revenue":rev,"operating_income":rev//4+n*1_000_000,"net_income":rev//5,
            "assets":rev*2,"current_assets":rev//2,"current_liabilities":rev//4,"total_liabilities":rev,
            "operating_cash_flow":rev//3,"cash_and_equivalents":rev//6}

def make_demo(path:Path):
    if (path/"manifest.json").exists():
        if checked_snapshot(path)["kind"]!="synthetic": raise ValueError("Demo cannot overwrite SEC snapshot")
        return checked_snapshot(path)
    raw=path/"raw"; raw.mkdir(parents=True,exist_ok=True)
    docs=[]; sources=[]
    for i,(ticker,company) in enumerate(COMPANIES.items()):
        facts={"cik":900000+i,"facts":{"us-gaap":{}}}
        fpath=raw/f"{ticker}_facts.json"
        for y in range(2022,2025):
            acc=f"DEMO-{ticker}-{y}"; end=f"{y}-12-31"; start=f"{y}-01-01"; filed=f"{y+1}-02-15"
            vals=demo_values(i,y)
            topic=TOPICS[ticker][1 if y==2024 else 0]
            html=f"""<!doctype html><html><head><title>FICTIONAL EXAMPLE</title></head><body>
<h1>Item 1. Business</h1><p>{escape(company)} is a fictional issuer used for a local software test. The business serves commercial customers and operates a sample international business.</p>
<h1>Item 1A. Risk Factors</h1><p>{escape(topic)}</p><p>Competition from other providers could reduce pricing power. Operating results can vary with demand, customer contract timing and general economic conditions.</p>
<h1>Item 2. Properties</h1><p>Sample locations.</p><h1>Item 7. Management's Discussion and Analysis</h1>
<p>In this fictional annual period, sales and operating expenses are affected by customer demand. Management monitors operating margins and cash generation.</p>
<h1>Item 8. Financial Statements</h1><p>Consolidated statements, USD (unscaled) — synthetic data.</p>
<table><caption>Financial summary (USD)</caption><tr><th>Metric</th><th>FY{y}</th></tr>{''.join(f'<tr><td>{m.replace("_"," ")}</td><td>{v}</td></tr>' for m,v in vals.items())}</table>
<h1>Item 9. Changes</h1><p>End of fictional filing.</p></body></html>"""
            p=raw/f"{ticker}_{y}.html"; p.write_text(html,encoding="utf-8")
            for m,(kind,tags) in METRICS.items():
                r={"val":vals[m],"end":end,"accn":acc,"form":"10-K","filed":filed,"fy":y,"fp":"FY"}
                if kind=="duration": r["start"]=start
                facts["facts"]["us-gaap"].setdefault(tags[0],{"units":{"USD":[]}})["units"]["USD"].append(r)
            docs.append({"doc_id":acc,"ticker":ticker,"company":company,"cik":str(900000+i),"fiscal_year":y,"period_end":end,
                         "filed_date":filed,"accession":acc,"form":"10-K","source_url":None,"raw_path":p.relative_to(path).as_posix(),
                         "facts_path":fpath.relative_to(path).as_posix(),"sha256":sha(p.read_bytes()),"fiscal_focus_checked":False})
        dump(fpath,facts); sources.append({"path":fpath.relative_to(path).as_posix(),"url":None,"sha256":sha(fpath.read_bytes())})
    manifest={"snapshot_id":path.name,"kind":"synthetic","created_at":now(),"documents":docs,"fact_sources":sources,
              "policy":"All companies, filings, facts and citations in this snapshot are fictional test fixtures."}
    dump(path/"manifest.json",manifest)
    return manifest

def init_demo(path):
    make_demo(path); p=parse_snapshot(path); f=normalize_snapshot(path)
    return {"parse":p,"facts":f}
