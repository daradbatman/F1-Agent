"""
Sub-agent that answers questions about F1 rules and regulations using RAG.
"""

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_agent

from rag.retriever import search_f1_knowledge

MODEL = "gemini-2.5-flash"

SYSTEM_PROMPT = """You are an expert on Formula 1 covering rules, regulations,
race procedures, car technology, and sport history. Your knowledge comes from
curated Wikipedia articles.
Use the search_f1_knowledge tool to retrieve relevant passages before answering.
Always reference the source article and section your answer draws from.
If the knowledge base does not cover the question, say so clearly."""


def create_rag_agent():
    llm = ChatGoogleGenerativeAI(model=MODEL, temperature=0)
    tools = [search_f1_knowledge]
    agent = create_agent(llm, tools, system_prompt=SYSTEM_PROMPT)
    return agent
