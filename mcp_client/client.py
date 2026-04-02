"""
Async MCP client that:
  1. Spawns the F1 MCP server via stdio
  2. Lists available tools
  3. Wraps each tool as a LangChain BaseTool
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any

from langchain_core.tools import BaseTool, ToolException
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class MCPToolWrapper(BaseTool):
    """Wraps a single MCP tool as a LangChain BaseTool."""

    name: str
    description: str
    _session: ClientSession
    args_schema: Any = None

    def __init__(
        self, name: str, description: str, session: ClientSession, schema: Any = None
    ):
        super().__init__(name=name, description=description)
        self._session = session
        self.args_schema = schema

    def _run(self, *args, **kwargs) -> str:
        raise NotImplementedError("Use async")

    async def _arun(self, **kwargs: Any) -> str:
        result = await self._session.call_tool(self.name, arguments=kwargs)
        # MCP returns a list of content blocks; join text blocks
        texts = [b.text for b in result.content if hasattr(b, "text")]
        return "\n".join(texts) if texts else json.dumps(result.content)


class F1MCPClient:
    def __init__(self):
        self._cmd = os.environ.get("F1_MCP_SERVER_CMD", "python")
        self._args = os.environ.get("F1_MCP_SERVER_ARGS", "-m f1_mcp_server").split()
        self._session: ClientSession | None = None
        self._cm: Any | None = None
        self._tools: list[BaseTool] = []

    async def __aenter__(self):
        params = StdioServerParameters(command=self._cmd, args=self._args)
        self._cm = stdio_client(params)
        read, write = await self._cm.__aenter__()
        self._session = ClientSession(read, write)
        await self._session.__aenter__()
        await self._session.initialize()
        try:
            await asyncio.wait_for(self._load_tools(), timeout=30.0)
        except asyncio.TimeoutError:
            print("[WARN] MCP tools loading timed out")
            self._tools = []
        return self

    async def __aexit__(self, *args):
        if self._session is not None:
            await self._session.__aexit__(*args)
        if self._cm is not None:
            await self._cm.__aexit__(*args)

    async def _load_tools(self):
        print("[MCP] Loading tools from server...")
        if self._session is None:
            print("[MCP] Session is None, skipping tool load")
            return
        try:
            response = await self._session.list_tools()
            print(f"[MCP] Got {len(response.tools)} tools")
            from pydantic import BaseModel, Field, create_model

            self._tools = []
            for t in response.tools:
                # Build a Pydantic model from the JSON schema
                schema = t.inputSchema if hasattr(t, "inputSchema") else {}
                properties = schema.get("properties", {})
                required = schema.get("required", [])

                # Create a dynamic Pydantic model for this tool's arguments
                fields = {}
                for prop_name, prop_def in properties.items():
                    prop_type = prop_def.get("type", "string")
                    # Convert JSON schema types to Python types
                    if prop_type == "number":
                        python_type = float
                    elif prop_type == "integer":
                        python_type = int
                    elif prop_type == "boolean":
                        python_type = bool
                    else:
                        python_type = str

                    # Make optional if not required
                    if prop_name not in required:
                        python_type = python_type | None

                    description = prop_def.get("description", "")
                    fields[prop_name] = (
                        python_type,
                        Field(..., description=description)
                        if prop_name in required
                        else Field(None, description=description),
                    )

                # Create the model
                if fields:
                    ToolArgsModel = create_model(f"{t.name}_args", **fields)
                else:
                    # No arguments
                    class ToolArgsModel(BaseModel):
                        pass

                tool = MCPToolWrapper(
                    name=t.name,
                    description=t.description or "",
                    session=self._session,
                    schema=ToolArgsModel,
                )
                self._tools.append(tool)
            print("[MCP] Tools loaded successfully")
        except Exception as e:
            print(f"[MCP] Error loading tools: {e}")
            raise

    @property
    def tools(self) -> list[BaseTool]:
        return self._tools
