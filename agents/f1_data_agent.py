"""
Sub-agent with access to live/historical F1 data via MCP tools.
Receives a task string from the orchestrator and returns a string answer.
"""

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_agent

from mcp_client.client import F1MCPClient

MODEL = "gemini-2.5-flash"

SYSTEM_PROMPT = """You are an F1 data analyst with access to live and historical
Formula 1 data. Answer questions about race results, driver standings, constructor
standings, lap times, qualifying, pit stops, and race schedules.
Always cite the specific race / season / round your data refers to.
Be concise but precise."""


async def create_f1_data_agent(mcp_client: F1MCPClient):
    llm = ChatGoogleGenerativeAI(model=MODEL, temperature=0)
    tools = mcp_client.tools
    agent = create_agent(llm, tools, system_prompt=SYSTEM_PROMPT)
    return agent
