"""
FastAPI gateway. Exposes:
   POST /chat         — main chat endpoint (returns full response)
   POST /chat/stream  — streaming chat endpoint (returns SSE stream)
   GET  /health       — liveness check
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from agents.orchestrator import build_orchestrator_async
from mcp_client.client import F1MCPClient

load_dotenv()

# ── Request / Response models ─────────────────────────────────────────────────


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None  # Reserved for future conversation memory


class ChatResponse(BaseModel):
    reply: str
    session_id: str | None = None


# ── App lifecycle ─────────────────────────────────────────────────────────────

_mcp_client: F1MCPClient | None = None
_orchestrator = None
_lifespan_executed = False


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global _mcp_client, _orchestrator, _lifespan_executed
    import asyncio
    import traceback

    _lifespan_executed = True
    try:
        print("[API] Initializing MCP client...")
        _mcp_client = F1MCPClient()
        await asyncio.wait_for(_mcp_client.__aenter__(), timeout=60.0)
        print("[API] MCP client initialized")
        print("[API] Building orchestrator...")
        _orchestrator = await asyncio.wait_for(
            build_orchestrator_async(_mcp_client), timeout=60.0
        )
        print("[OK] F1 Agent ready.")
    except asyncio.TimeoutError as e:
        print(f"[WARN] Initialization timed out: {e}")
        traceback.print_exc()
        _mcp_client = None
        _orchestrator = None
    except Exception as e:
        print(f"[ERROR] Initialization failed: {e}")
        traceback.print_exc()
        _mcp_client = None
        _orchestrator = None
    yield
    if _mcp_client is not None:
        await _mcp_client.__aexit__(None, None, None)


app = FastAPI(title="F1 Agent API", version="0.1.0", lifespan=lifespan)

# ── Endpoints ─────────────────────────────────────────────────────────────────


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if _orchestrator is None:
        raise HTTPException(status_code=503, detail="Agent not ready")
    try:
        result = await _orchestrator.ainvoke(
            {
                "messages": [HumanMessage(content=request.message)],
                "route": "",
                "data_response": "",
                "rag_response": "",
            }
        )
        reply = result["messages"][-1].content
        return ChatResponse(reply=reply, session_id=request.session_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """Stream the response as it's being generated using Server-Sent Events."""
    if _orchestrator is None:
        raise HTTPException(status_code=503, detail="Agent not ready")

    async def event_generator():
        import json

        try:
            # Send initial event
            yield f"data: {json.dumps({'type': 'start', 'message': request.message})}\n\n"

            # Initialize state
            state = {
                "messages": [HumanMessage(content=request.message)],
                "route": "",
                "data_response": "",
                "rag_response": "",
            }

            # Use astream_events to get detailed node execution events
            try:
                async for event in _orchestrator.astream_events(state, version="v1"):
                    event_type = event.get("event", "")

                    # Emit routing decision
                    if event_type == "on_chain_end" and event.get("name") == "router":
                        output = event.get("data", {}).get("output", {})
                        route = output.get("route")
                        if route:
                            yield f"data: {json.dumps({'type': 'route', 'route': route})}\n\n"

                    # Emit F1 data response
                    elif (
                        event_type == "on_chain_end" and event.get("name") == "f1_data"
                    ):
                        output = event.get("data", {}).get("output", {})
                        data_response = output.get("data_response")
                        if data_response:
                            yield f"data: {json.dumps({'type': 'partial', 'agent': 'f1_data', 'text': data_response})}\n\n"

                    # Emit RAG response
                    elif event_type == "on_chain_end" and event.get("name") == "rag":
                        output = event.get("data", {}).get("output", {})
                        rag_response = output.get("rag_response")
                        if rag_response:
                            yield f"data: {json.dumps({'type': 'partial', 'agent': 'rag', 'text': rag_response})}\n\n"

                    # Emit final response
                    elif event_type == "on_chain_end" and "synth" in event.get(
                        "name", ""
                    ):
                        output = event.get("data", {}).get("output", {})
                        messages = output.get("messages", [])
                        if messages:
                            last_msg = messages[-1]
                            if hasattr(last_msg, "content"):
                                content = last_msg.content
                            else:
                                content = str(last_msg)
                            yield f"data: {json.dumps({'type': 'final', 'text': content})}\n\n"
            except Exception as e:
                # Fallback: use ainvoke for older API versions
                result = await _orchestrator.ainvoke(state)
                reply = result["messages"][-1].content
                yield f"data: {json.dumps({'type': 'final', 'text': reply})}\n\n"

            # Send completion event
            yield 'data: {"type": "complete"}\n\n'

        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'error': str(exc)})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
