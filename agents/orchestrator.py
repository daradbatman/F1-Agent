"""
LangGraph supervisor that routes queries to the appropriate sub-agents.

Routing logic:
  - Questions about results, standings, lap times, schedules → F1 Data Agent
  - Questions about rules, regulations, penalties, car specs  → RAG Agent
  - Ambiguous or compound questions                          → Both agents (parallel)
"""

from __future__ import annotations

from typing import Annotated, Literal, Sequence
import operator

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from pydantic import BaseModel
from typing_extensions import TypedDict

from agents.f1_data_agent import create_f1_data_agent
from agents.rag_agent import create_rag_agent
from mcp_client.client import F1MCPClient

MODEL = "gemini-2.5-flash"

# ── State ────────────────────────────────────────────────────────────────────


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    route: str  # "data" | "regulations" | "both"
    data_response: str
    rag_response: str


# ── Router ───────────────────────────────────────────────────────────────────


class RouteDecision(BaseModel):
    route: Literal["data", "regulations", "both"]
    reasoning: str


ROUTER_SYSTEM = """You are a routing agent for an F1 assistant.
Given a user question, decide which agent should handle it:
- "data"        → questions about race results, standings, lap times, qualifying,
                   pit stops, race calendar, driver career stats
- "regulations" → questions about rules, penalties, technical specs, car legality,
                   sporting procedures, budget cap, flags, stewards, race format,
                   historical records, championship history
- "both"        → compound questions that require both live/historical data
                   AND contextual or regulatory knowledge

Respond with valid JSON matching the RouteDecision schema."""


async def router_node(state: AgentState) -> dict:
    llm = ChatGoogleGenerativeAI(model=MODEL, temperature=0)
    structured_llm = llm.with_structured_output(RouteDecision)
    question = state["messages"][-1].content
    decision: RouteDecision = await structured_llm.ainvoke(
        [HumanMessage(content=f"Route this question: {question}")]
    )
    return {"route": decision.route}


# ── Sub-agent caller nodes ────────────────────────────────────────────────────


async def f1_data_node(state: AgentState, agent) -> dict:
    if state["route"] not in ("data", "both"):
        return {"data_response": ""}
    result = await agent.ainvoke({"messages": state["messages"]})
    answer = result["messages"][-1].content
    return {"data_response": answer}


async def rag_node(state: AgentState, agent) -> dict:
    if state["route"] not in ("regulations", "both"):
        return {"rag_response": ""}
    result = await agent.ainvoke({"messages": state["messages"]})
    answer = result["messages"][-1].content
    return {"rag_response": answer}


# ── Synthesiser ───────────────────────────────────────────────────────────────

SYNTH_SYSTEM = """You are the final response synthesiser for an F1 assistant.
You receive partial answers from specialist sub-agents and must combine them into
a single, coherent, well-structured answer. Do not mention internal routing.
Cite sources (race names, regulation articles) where provided by the sub-agents."""


async def synthesiser_node(state: AgentState) -> dict:
    llm = ChatGoogleGenerativeAI(model=MODEL, temperature=0.2)
    parts = []
    if state.get("data_response"):
        parts.append(f"<f1_data_agent>\n{state['data_response']}\n</f1_data_agent>")
    if state.get("rag_response"):
        parts.append(f"<rag_agent>\n{state['rag_response']}\n</rag_agent>")
    combined = "\n\n".join(parts)
    user_question = state["messages"][-1].content
    prompt = f"""User question: {user_question}

Sub-agent outputs:
{combined}

Write the final response:"""
    response = await llm.ainvoke(
        [HumanMessage(content=SYNTH_SYSTEM), HumanMessage(content=prompt)]
    )
    return {"messages": [AIMessage(content=response.content)]}


# ── Graph builder ─────────────────────────────────────────────────────────────


async def build_orchestrator_async(mcp_client: F1MCPClient):
    """Build orchestrator graph (async version for use in lifespan context)."""
    f1_agent = await create_f1_data_agent(mcp_client)
    rag_agent = create_rag_agent()

    graph = StateGraph(AgentState)

    # Create wrapper functions that properly handle async nodes
    async def f1_data_wrapper(state):
        return await f1_data_node(state, f1_agent)

    async def rag_wrapper(state):
        return await rag_node(state, rag_agent)

    graph.add_node("router", router_node)
    graph.add_node("f1_data", f1_data_wrapper)
    graph.add_node("rag", rag_wrapper)
    graph.add_node("synth", synthesiser_node)

    graph.set_entry_point("router")

    # After routing, run both sub-agent nodes (they self-skip if not needed)
    graph.add_edge("router", "f1_data")
    graph.add_edge("router", "rag")
    graph.add_edge("f1_data", "synth")
    graph.add_edge("rag", "synth")
    graph.add_edge("synth", END)

    return graph.compile()


def build_orchestrator(mcp_client: F1MCPClient):
    """Synchronous wrapper - use build_orchestrator_async in async contexts."""
    import asyncio

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        # No running loop, safe to use run_until_complete
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(build_orchestrator_async(mcp_client))
        finally:
            loop.close()
    else:
        # Already in async context - this should use async version instead
        raise RuntimeError(
            "build_orchestrator() called from async context. "
            "Use build_orchestrator_async() instead."
        )
