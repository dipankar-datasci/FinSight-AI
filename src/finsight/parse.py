"""HTML-first processing: preserve narrative headings, tables and stable source locations."""
from __future__ import annotations
import re
from bs4 import BeautifulSoup, Tag
from .common import clean,key,jsonl,checked_snapshot,dump,sha
from .ingest import verify_raw

ITEM=re.compile(r"^item\s+(1[0-6]|1[abc]|7a|9[abc]|[1-9])(?=\s|[.\-–:]|$)\s*[.\-–:]?\s*(.*)$",re.I)
PAGE_PART=re.compile(r"^p\s*a\s*r\s*t\s+[ivx]+(?:\s*,\s*[ivx]+)*$",re.I)
PAGE_ITEM=re.compile(r"^item\s+\d{1,2}[a-z]?(?:\s*,\s*\d{1,2}[a-z]?)*\.?$",re.I)
TITLES={"1":"Business","1a":"Risk Factors","7":"Management's Discussion and Analysis","8":"Financial Statements"}
TARGET=set(TITLES)
BLOCKS={"p","div","h1","h2","h3","h4","h5","li","blockquote"}

def table_rows(table):
    result=[]
    for tr in table.find_all("tr"):
        if tr.find_parent("table") is not table: continue
        cells=[]
        for td in tr.find_all(["td","th"],recursive=False):
            val=clean(td.get_text(" ",strip=True))
            cells.append({"text":val,"colspan":td.get("colspan","1"),"rowspan":td.get("rowspan","1"),"header":td.name=="th"})
        if any(x["text"] for x in cells): result.append(cells)
    return result

def table_item_heading(table, rows):
    """Recognize a layout table used as a section heading, not a data table.

    Some 10-Ks put the Item label and its title in separate cells, with
    an additional empty layout row. table_rows already drops empty rows.
    Require exactly one substantive row and two nonempty cells; reject
    linked navigation entries, nested tables and numeric values.
    """
    if len(rows)!=1 or table.find("table") or table.find("a",href=True):
        return None
    cells=[cell["text"] for cell in rows[0] if cell["text"]]
    if len(cells)!=2:
        return None
    label,title=cells
    match=ITEM.fullmatch(label)
    if not match or match.group(2) or not re.match(r"[A-Za-z]",title):
        return None
    heading=f"{label} {title}"
    return heading if len(heading)<=220 else None


def page_header_blocks(blocks):
    """Identify printed page furniture: page number, PART, bare Item label.

    Require the whole three-block pattern so genuine titled Item headings
    (and standalone bare headings in other layouts) remain section boundaries.
    Keep original block indices for reproducible source locators.
    """
    ignored=set()
    for i in range(2,len(blocks)):
        prev,part,item=blocks[i-2:i+1]
        if prev[0]==part[0]==item[0]=="text":
            if (re.fullmatch(r"\d{1,4}",prev[2]) and PAGE_PART.fullmatch(part[2])
                    and PAGE_ITEM.fullmatch(item[2])):
                ignored.update((i-2,i-1,i))
    return ignored

def parse_document(html,doc,chunk_words=220,overlap=35):
    if not 0<=overlap<chunk_words: raise ValueError("Invalid overlap")
    soup=BeautifulSoup(html,"html.parser")
    for el in list(soup.find_all(["script","style","noscript","ix:hidden","ix:header"])):
        el.decompose()
    for el in list(soup.find_all(lambda t: isinstance(t,Tag) and (t.has_attr("hidden") or "display:none" in str(t.get("style","")).lower().replace(" ","")))):
        if el.parent is not None: el.decompose()
    blocks=[]
    table_headings=0
    for el in soup.find_all(list(BLOCKS|{"table"})):
        if el.find_parent("table") or el.find_parent("a"): continue
        if el.name=="table":
            rs=table_rows(el)
            if rs:
                heading=table_item_heading(el,rs)
                if heading is not None:
                    # Preserve the block index and reuse the existing Item
                    # boundary/scoring logic for both selected and excluded sections.
                    blocks.append(("text",el,heading))
                    table_headings+=1
                else:
                    blocks.append(("table",el,rs))
        else:
            if el.find(list(BLOCKS|{"table"})): continue
            t=clean(el.get_text(" ",strip=True))
            if t: blocks.append(("text",el,t))
    # Table-of-contents markers are usually followed by another heading, not a substantial section.
    # Score each occurrence based on nearby body text before the next Item marker.
    ignored=page_header_blocks(blocks)
    markers=[]
    for i,(typ,el,val) in enumerate(blocks):
        if i in ignored or typ!="text" or len(val)>220: continue
        m=ITEM.match(val)
        if m and (not m.group(2) or not m.group(2)[0].isdigit()):
            markers.append((i,m.group(1).lower()))
    chosen={}
    for j,(i,sec) in enumerate(markers):
        end=markers[j+1][0] if j+1<len(markers) else len(blocks)
        score=sum(len(v) for k,(typ,_,v) in enumerate(blocks[i+1:end],i+1) if typ=="text" and k not in ignored)
        # Include table rows in financial-statement section score.
        score+=sum(len(v)*80 for typ,_,v in blocks[i+1:end] if typ=="table")
        if sec in TARGET and (sec not in chosen or score>chosen[sec][2]):
            chosen[sec]=(i,end,score)
    records=[]
    def record(sec,part,text,loc,extra=None):
        if not text.strip(): return
        base={k:doc[k] for k in ["doc_id","ticker","company","fiscal_year","period_end","accession","source_url"]}
        base.update({"chunk_id":key(doc["doc_id"],sec,part,loc,text),"section":sec,"section_title":TITLES.get(sec,"Filing"),
                     "modality":part,"locator":loc,"text":text,
                     "search_text":f'{doc["ticker"]} {doc["company"]} FY{doc["fiscal_year"]} {TITLES.get(sec,"Filing")} {text}'})
        if extra: base.update(extra)
        records.append(base)
    for sec,(start,end,score) in chosen.items():
        # Do not index likely TOC-only markers.
        if score<80: continue
        texts=[]; locs=[]
        def flush():
            if not texts: return
            # Preserve paragraph boundary where possible, then bounded overlapping word spans.
            words=" ".join(texts).split()
            step=chunk_words-overlap
            for pos in range(0,len(words),step):
                span=words[pos:pos+chunk_words]
                record(sec,"text"," ".join(span),f"blocks {locs[0]}–{locs[-1]}; word offset {pos}")
                if pos+chunk_words>=len(words): break
            texts.clear(); locs.clear()
        for idx,(typ,el,val) in enumerate(blocks[start+1:end],start+1):
            if idx in ignored: continue
            if typ=="text": texts.append(val); locs.append(idx); continue
            heading=texts[-1][:160] if texts else TITLES[sec]
            flush()
            if sec!="8": continue
            caption=el.find("caption")
            title=clean(caption.get_text(" ",strip=True)) if caption else heading
            headers=[" | ".join(c["text"] for c in row) for row in val[:3]]
            for j,row in enumerate(val):
                cells=" | ".join(c["text"] for c in row)
                if not cells.strip(" |"): continue
                text=f"Table context: {title}. Leading rows: {' / '.join(headers)}. Row {j+1}: {cells}"
                record(sec,"table",text,f"table block {idx}, row {j+1}",{"table_title":title,"cells":row,"leading_rows":val[:3]})
        flush()
    counts={}
    warnings=[]
    for sec in TITLES:
        cs=[x for x in records if x["section"]==sec]
        counts[sec]={"text_chunks":sum(x["modality"]=="text" for x in cs),
                     "table_chunks":sum(x["modality"]=="table" for x in cs)}
    if not counts["8"]["table_chunks"]:
        warnings.append("No Item 8 table chunks; inspect source layout before indexing financial tables.")
    return records,{"sections":{sec:score for sec,(_,_,score) in chosen.items()},
                    "chunk_count":len(records),"section_chunk_counts":counts,
                    "page_header_blocks_ignored":len(ignored),
                    "table_item_headings_detected":table_headings,
                    "quality_warnings":warnings}

def parse_snapshot(path):
    m=checked_snapshot(path); verify_raw(path,m)
    all_records=[]; reports=[]
    for d in m["documents"]:
        cs,report=parse_document((path/d["raw_path"]).read_bytes(),d)
        if not cs: raise ValueError(f"No body chunks found for {d['doc_id']}; inspect filing/parser")
        all_records.extend(cs); reports.append({"doc_id":d["doc_id"],**report,
                          "missing_sections":sorted(TARGET-set(c["section"] for c in cs))})
    if len({x["chunk_id"] for x in all_records})!=len(all_records): raise ValueError("Duplicate chunk IDs")
    jsonl(path/"chunks.jsonl",all_records)
    dump(path/"parse_report.json",reports)
    return {"chunks":len(all_records),"documents":len(reports),"review":reports}
