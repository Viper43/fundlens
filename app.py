"""Web page:  streamlit run app.py"""
import asyncio
import json
import uuid

import streamlit as st
from groq import RateLimitError

from fundlens.agent import LIMIT_REACHED, FundLens, Reply, lookups

EXAMPLES = [
    "What is the NAV of Parag Parikh Flexi Cap?",
    "Compare Parag Parikh Flexi Cap and HDFC Flexi Cap over 5 years",
    "Top 5 performing small cap funds over 5 years",
    "Should I invest in small cap funds?",
]

st.set_page_config(page_title="FundLens", page_icon="📈")


@st.cache_resource
def load() -> FundLens:
    return FundLens()


def show(reply: Reply) -> None:
    st.markdown(reply.text)
    for warning in reply.warnings:
        st.warning(warning)
    if reply.steps:
        with st.expander("How I got this"):
            for number, step in enumerate(reply.steps, start=1):
                st.markdown(f"**{number}. {step.tool}** `{json.dumps(step.inputs)}`" + (" (failed)" if step.failed else ""))
                st.code(step.result[:1500], language="json")


def run(work) -> None:
    """Run one agent call and add its reply to the chat."""
    try:
        with st.spinner("Checking the fund data..."):
            st.session_state.chat.append(("assistant", asyncio.run(work)))
    except RateLimitError:
        st.session_state.chat.append(("assistant", Reply(LIMIT_REACHED, "error")))
    except Exception as error:  # e.g. wrong key or no internet
        st.session_state.chat.append(("assistant", Reply(f"Something went wrong: {error}", "error")))


lens = load()
st.session_state.setdefault("chat", [])
st.session_state.setdefault("conversation", str(uuid.uuid4()))

st.title("FundLens")
st.write("Ask about Indian mutual funds. An agent fetches live prices and shows every step it took.")
if lens.mode == "offline":
    st.info("Demo mode: simple rules choose the tools. Add a Groq key to `.env` to let an AI model do it.")

last = st.session_state.chat[-1][1] if st.session_state.chat else None
waiting = isinstance(last, Reply) and bool(last.waiting_for)
question = st.chat_input("Approve or decline first." if waiting else "For example: how much did HDFC Flexi Cap grow in 3 years?",
                         disabled=waiting)
if not st.session_state.chat:
    for example in EXAMPLES:
        if st.button(example):
            question = example

if question and not waiting:
    st.session_state.chat.append(("user", question))
    run(lens.ask(question, st.session_state.conversation))
    st.rerun()

for role, message in st.session_state.chat:
    with st.chat_message(role):
        # A one-line "a if x else b" here would make Streamlit print its result on the page.
        if isinstance(message, str):
            st.markdown(message)
        else:
            show(message)

if lens.mode == "ai" and isinstance(last, Reply) and not waiting and lookups(last.steps):
    if st.button("Write a report"):
        asked = next(message for role, message in reversed(st.session_state.chat) if role == "user")
        run(lens.report(asked, last.steps))
        st.rerun()

if waiting:
    for call in last.waiting_for:
        st.markdown(f"**{call['tool']}** `{json.dumps(call['inputs'])}`")
    yes, no = st.columns(2)
    # New buttons for every request, so that a double click can't also approve the next one, unseen.
    request = f"{len(st.session_state.chat)}-{len(last.steps)}"
    approved = yes.button("Approve", key=f"yes-{request}", type="primary", width="stretch")
    if approved or no.button("Decline", key=f"no-{request}", width="stretch"):
        st.session_state.chat.pop()  # the next reply replaces "I need your OK", and lists every step
        run(lens.answer_approval(approved, st.session_state.conversation))
        st.rerun()

with st.sidebar:
    if st.button("New conversation", width="stretch"):
        st.session_state.chat, st.session_state.conversation = [], str(uuid.uuid4())
        st.rerun()
    st.caption("Prices: AMFI, most of them through mfapi.in. This app gives information, not investment advice.")
