from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

class Query(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    question: str=Field(min_length=1,max_length=1200)
    tickers: list[str]=Field(default_factory=list,max_length=5)
    fiscal_years: list[int]=Field(default_factory=list,max_length=10)
    mode: Literal["dense","sparse","hybrid","reranked","agentic"]="agentic"

class FilingQuery(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    doc_id: str=Field(min_length=4,max_length=64)
    question: str=Field(min_length=1,max_length=1200)
    mode: Literal["dense","sparse","hybrid","reranked","agentic"]="agentic"

class WatchlistCreate(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    name: str=Field(min_length=1,max_length=80)
    tickers: list[str]=Field(min_length=1,max_length=5)
    fiscal_years: list[int]=Field(min_length=1,max_length=10)

class MemoCreate(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    title: str=Field(min_length=1,max_length=140)
    template: Literal["company_brief","peer_comparison"]
    tickers: list[str]=Field(min_length=1,max_length=2)
    fiscal_years: list[int]=Field(min_length=1,max_length=3)
    metrics: list[str]=Field(default_factory=list,max_length=14)
    notes: str=Field(default="",max_length=4000)
    tags: list[str]=Field(default_factory=list,max_length=12)
    source_request_id: str|None=Field(default=None,max_length=64)

class MemoUpdate(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    title: str|None=Field(default=None,min_length=1,max_length=140)
    notes: str|None=Field(default=None,max_length=4000)
    tags: list[str]|None=Field(default=None,max_length=12)

class MemoAttachItem(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    item_type: Literal["query_result","analytics_snapshot","screening_result"]
    source_request_id: str|None=Field(default=None,max_length=64)
    metrics: list[str]=Field(default_factory=list,max_length=14)

class NumericScreenRequest(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    tickers: list[str]=Field(min_length=1,max_length=5)
    fiscal_year: int=Field(ge=2000,le=2030)
    check_ids: list[str]=Field(default_factory=list,max_length=5)
    thresholds: dict[str,float]=Field(default_factory=dict)

class DisclosureScreenRequest(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    tickers: list[str]=Field(min_length=1,max_length=2)
    fiscal_year: int=Field(ge=2000,le=2030)
    check_id: str=Field(min_length=1,max_length=40)

class AuthRegister(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    email: str=Field(min_length=5,max_length=180)
    password: str=Field(min_length=8,max_length=128)
    display_name: str=Field(min_length=1,max_length=80)

class AuthLogin(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    email: str=Field(min_length=5,max_length=180)
    password: str=Field(min_length=1,max_length=128)

class ProfileUpdate(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    display_name: str=Field(min_length=1,max_length=80)

class ConversationCreate(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    title: str=Field(default="New Research Chat",min_length=1,max_length=120)
    tickers: list[str]=Field(default_factory=list,max_length=5)
    fiscal_years: list[int]=Field(default_factory=list,max_length=10)
    filing_doc_id: str|None=Field(default=None,min_length=4,max_length=64)

class ConversationUpdate(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    title: str=Field(min_length=1,max_length=120)

class ConversationMessageCreate(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    message: str=Field(min_length=1,max_length=1200)
    tickers: list[str]|None=Field(default=None,max_length=5)
    fiscal_years: list[int]|None=Field(default=None,max_length=10)
    mode: Literal["dense","sparse","hybrid","reranked","agentic"]="agentic"
    client_turn_id: str|None=Field(default=None,min_length=4,max_length=64)

class Plan(BaseModel):
    model_config=ConfigDict(extra="forbid")
    intent: Literal["narrative","numeric","mixed","risk_delta","clarification_needed","unsupported"]
    metrics: list[str]=Field(default_factory=list,max_length=8)
    narrative_query: str=Field(default="",max_length=500)
    reason: str=Field(default="",max_length=300)

class Quote(BaseModel):
    model_config=ConfigDict(extra="forbid")
    id:str
    quote:str=Field(min_length=12,max_length=1000)
class QuoteSelection(BaseModel):
    model_config=ConfigDict(extra="forbid")
    quotes:list[Quote]=Field(default_factory=list,max_length=15)
