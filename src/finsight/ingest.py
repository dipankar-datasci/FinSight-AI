"""SEC acquisition: explicit identity, cached immutable input, no live network in queries."""
from __future__ import annotations
import json, re, time
from datetime import date
from pathlib import Path
from urllib.parse import urlparse, quote
import requests
from bs4 import BeautifulSoup
from .common import now, sha, dump, load, checked_snapshot, clean
import os

SEC_HOSTS={"www.sec.gov","data.sec.gov"}
ALLOWED_TICKERS={"AAPL","MSFT","GOOGL","AMZN","META"}
MAX_BYTES=100*1024*1024

class SECClient:
    def __init__(self, user_agent=None, interval=0.65, session=None):
        self.ua=user_agent or os.getenv("SEC_USER_AGENT","")
        if not re.search(r"[^\s@]+@[^\s@]+\.[^\s@]+",self.ua) or "example.com" in self.ua.lower():
            raise ValueError("Set SEC_USER_AGENT to your real project/name and contact email in .env.")
        self.session=session or requests.Session()
        self.interval=max(interval,0.5)
        self.last=0.0
    def get(self,url,path:Path):
        u=urlparse(url)
        if u.scheme!="https" or u.netloc not in SEC_HOSTS or u.username or u.password:
            raise ValueError("Only approved SEC HTTPS URLs are permitted.")
        if path.exists():
            return path.read_bytes()
        for attempt in range(4):
            time.sleep(max(0,self.interval-(time.monotonic()-self.last)))
            self.last=time.monotonic()
            try:
                with self.session.get(url,headers={"User-Agent":self.ua,"Accept-Encoding":"gzip, deflate"},
                                      timeout=(10,60),allow_redirects=False,stream=True) as response:
                    if response.status_code==403:
                        raise RuntimeError("SEC returned 403. Stop; check fair-access requirements or try later from an allowed network.")
                    if response.status_code==429 or 500<=response.status_code<600:
                        if attempt==3: response.raise_for_status()
                        time.sleep(min(15,2**attempt)); continue
                    if response.status_code!=200:
                        raise RuntimeError(f"Unexpected SEC status {response.status_code}; redirects not followed.")
                    chunks=[]; total=0
                    for chunk in response.iter_content(65536):
                        total+=len(chunk)
                        if total>MAX_BYTES: raise ValueError("SEC download exceeded size limit")
                        chunks.append(chunk)
                data=b"".join(chunks)
                # Reject invalid data before caching it.
                if path.suffix==".json":
                    json.loads(data)
                elif b"<html" not in data[:100000].lower() or b"automated tool" in data[:10000].lower():
                    raise ValueError("Not an expected filing HTML response")
                path.parent.mkdir(parents=True,exist_ok=True)
                tmp=path.with_suffix(path.suffix+".tmp"); tmp.write_bytes(data); tmp.replace(path)
                return data
            except (requests.Timeout,requests.ConnectionError):
                if attempt==3: raise
                time.sleep(2**attempt)
        raise RuntimeError("SEC request exhausted retries")
    def json(self,url,path):
        return json.loads(self.get(url,path))

def rows(arrays):
    for i in range(len(arrays.get("accessionNumber",[]))):
        yield {k:v[i] for k,v in arrays.items() if isinstance(v,list) and len(v)>i}

def fiscal_meta(html):
    soup=BeautifulSoup(html,"html.parser")
    out={}
    for el in soup.find_all(lambda t:t.has_attr("name") and str(t.get("name","")).lower().startswith("dei:")):
        tag=str(el["name"]).lower().split(":")[-1]
        if tag in {"documentfiscalyearfocus","documentperiodenddate","documenttype"}:
            value=clean(el.get_text(" ",strip=True))
            if value: out.setdefault(tag,value)
    return out

def select_filings(submission, years, historical=()):
    # Scope limited to named US issuers whose fiscal-year label uses period-end year.
    all_rows=list(rows(submission["filings"]["recent"]))
    for old in historical: all_rows.extend(rows(old))
    selected={}
    for year in years:
        candidates={}
        for r in all_rows:
            if r.get("form")!="10-K": continue
            try: end=date.fromisoformat(r["reportDate"])
            except (ValueError,KeyError): continue
            if end.year==year:
                candidates[r["accessionNumber"]]=r
        if len(candidates)!=1:
            raise ValueError(f"Expected one original 10-K for fiscal period ending in {year}; found {len(candidates)}.")
        selected[year]=next(iter(candidates.values()))
    return selected

def ingest(path:Path,tickers,years,client=None):
    if not tickers or not set(tickers)<=ALLOWED_TICKERS or len(set(tickers))!=len(tickers):
        raise ValueError("Choose unique tickers from AAPL MSFT GOOGL AMZN META.")
    if not years or any(y<2015 or y>date.today().year for y in years) or len(set(years))!=len(years):
        raise ValueError("Choose unique historical fiscal years.")
    if (path/"manifest.json").exists():
        existing=checked_snapshot(path)
        expected={(d["ticker"],d["fiscal_year"]) for d in existing["documents"]}
        if existing["kind"]=="sec" and expected=={(t,y) for t in tickers for y in years}:
            verify_raw(path,existing); return existing
        raise ValueError("Snapshot already exists with different scope. Use a new --snapshot.")
    client=client or SECClient()
    raw=path/"raw"
    ticker_map=client.json("https://www.sec.gov/files/company_tickers.json",raw/"company_tickers.json")
    lookup={v["ticker"]:v for v in ticker_map.values()}
    documents=[]; sources=[]
    for ticker in tickers:
        cik=str(lookup[ticker]["cik_str"]).zfill(10)
        company=lookup[ticker]["title"]
        sub=client.json(f"https://data.sec.gov/submissions/CIK{cik}.json",raw/f"{cik}_submissions.json")
        older=[]
        for file in sub["filings"].get("files",[]):
            if any(int(file["filingFrom"][:4])<=y+1 and int(file["filingTo"][:4])>=y for y in years):
                fname=file["name"]
                if not re.fullmatch(r"[A-Za-z0-9_.-]+\.json",fname): raise ValueError("Invalid historical filename")
                older.append(client.json(f"https://data.sec.gov/submissions/{fname}",raw/fname))
        selected=select_filings(sub,years,older)
        fpath=raw/f"{cik}_facts.json"; furl=f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
        facts=client.json(furl,fpath)
        if int(facts["cik"])!=int(cik): raise ValueError("CIK mismatch in facts")
        sources.append({"path":str(fpath.relative_to(path)).replace(os.sep,"/"),"url":furl,"sha256":sha(fpath.read_bytes())})
        for y,r in selected.items():
            acc=r["accessionNumber"]; name=r["primaryDocument"]
            if not re.fullmatch(r"\d{10}-\d{2}-\d{6}",acc) or not re.fullmatch(r"[A-Za-z0-9_.-]+\.html?",name):
                raise ValueError("Invalid accession or primary document")
            url=f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-','')}/{quote(name)}"
            p=raw/f"{acc}.html"; data=client.get(url,p)
            meta=fiscal_meta(data)
            focus=meta.get("documentfiscalyearfocus")
            if focus and focus!=str(y): raise ValueError(f"Fiscal year focus mismatch: {focus}, expected {y}")
            if meta.get("documenttype") and meta["documenttype"].upper()!="10-K":
                raise ValueError("Inline filing form mismatch")
            documents.append(dict(doc_id=acc,ticker=ticker,company=company,cik=cik,fiscal_year=y,
                                  period_end=r["reportDate"],filed_date=r["filingDate"],accession=acc,
                                  form="10-K",source_url=url,raw_path=p.relative_to(path).as_posix(),
                                  sha256=sha(data),facts_path=fpath.relative_to(path).as_posix(),
                                  fiscal_focus_checked=bool(focus)))
    result={"snapshot_id":path.name,"kind":"sec","created_at":now(),"documents":documents,"fact_sources":sources,
            "policy":"Original selected accession, annual consolidated USD facts; FY selection verified against DEI where present."}
    dump(path/"manifest.json",result)
    return result

def verify_raw(path,manifest):
    for row in manifest["documents"]:
        p=path/row["raw_path"]
        if sha(p.read_bytes())!=row["sha256"]: raise ValueError(f"Raw filing changed: {p}")
    for row in manifest.get("fact_sources",[]):
        p=path/row["path"]
        if sha(p.read_bytes())!=row["sha256"]: raise ValueError(f"Fact JSON changed: {p}")
