"""Web API.   uvicorn fundlens.api:app      then open http://localhost:8000/docs"""
from functools import lru_cache

from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field

from .agent import FundLens, Reply

app = FastAPI(title="FundLens", description="Facts about Indian mutual funds from an AI agent. Not investment advice.")


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500, examples=["What is the NAV of Parag Parikh Flexi Cap?"])
    conversation: str = Field(default="default", max_length=100, description="Same value = same conversation")


class Approval(BaseModel):
    approved: bool
    conversation: str = Field(default="default", max_length=100)


@lru_cache(maxsize=1)
def get_lens() -> FundLens:
    return FundLens()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/ask")
async def ask(body: Question, lens: FundLens = Depends(get_lens)) -> Reply:
    return await lens.ask(body.question, body.conversation)


@app.post("/approve")
async def approve(body: Approval, lens: FundLens = Depends(get_lens)) -> Reply:
    """Only needed when a reply has `waiting_for` (see ASK_BEFORE_TOOLS)."""
    return await lens.answer_approval(body.approved, body.conversation)
