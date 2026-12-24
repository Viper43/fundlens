"""Web API.   uvicorn fundlens.api:app      then open http://localhost:8000/docs"""
import uuid
from functools import lru_cache

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from groq import RateLimitError
from pydantic import BaseModel, Field

from .agent import LIMIT_REACHED, FundLens, NothingToApprove, Reply

app = FastAPI(title="FundLens", description="Facts about Indian mutual funds from an AI agent. Not investment advice.")


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500, examples=["What is the NAV of Parag Parikh Flexi Cap?"])
    conversation: str = Field(default_factory=lambda: str(uuid.uuid4()), min_length=1, max_length=100, description=(
        "Leave it out to start a new conversation. To continue one, send the value from the last reply."))


class Approval(BaseModel):
    approved: bool
    conversation: str = Field(min_length=1, max_length=100, description="The value from the reply that has `waiting_for`")


@lru_cache(maxsize=1)
def get_lens() -> FundLens:
    return FundLens()


@app.exception_handler(RateLimitError)
def limit_reached(request: Request, error: RateLimitError) -> JSONResponse:
    return JSONResponse({"detail": LIMIT_REACHED}, status_code=429)


@app.exception_handler(NothingToApprove)
def nothing_to_approve(request: Request, error: NothingToApprove) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=409)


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
