from __future__ import annotations
import hashlib
import json
import os
import re
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()
def now():
    return datetime.now(timezone.utc).isoformat()
def sha(data: bytes):
    return hashlib.sha256(data).hexdigest()
def key(*parts):
    return sha("|".join(map(str, parts)).encode())[:24]
def dump(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))
def jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix+".tmp")
    with tmp.open("w",encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row,ensure_ascii=False)+"\n")
    tmp.replace(path)
def read_jsonl(path: Path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]
def append_jsonl(path: Path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a",encoding="utf-8") as f:
        f.write(json.dumps(row,ensure_ascii=False)+"\n")
def clean(text):
    return re.sub(r"\s+", " ", str(text)).strip()
def tokens(text):
    return re.findall(r"[a-z0-9]+(?:[.'-][a-z0-9]+)*",text.lower())
def root(snapshot=None, home=None):
    name = snapshot or os.getenv("FINSIGHT_SNAPSHOT","demo")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
        raise ValueError("Invalid snapshot name")
    return Path(home or os.getenv("FINSIGHT_HOME","data")) / name
def checked_snapshot(path: Path):
    if not (path/"manifest.json").is_file():
        raise ValueError(f"No snapshot at {path}. Run 'finsight demo-init' or ingest first.")
    return load(path/"manifest.json")
