from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

class Query(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    question: str=Field(min_length=1,max_length=1200)
    tickers: list[str]=Field(default_factory=list,max_length=5)
    fiscal_years: list[int]=Field(default_factory=list,max_length=10)
    mode: Literal["dense","sparse","hybrid","reranked","agentic"]="agentic"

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
