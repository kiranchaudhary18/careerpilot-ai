"""LangGraph StateGraph builder for the CareerPilot AI Career Assistant."""

from langgraph.graph import END, START, StateGraph

from app.ai.agents.nodes import (
    AgentLLMClient,
    make_agent_node,
    make_tool_node,
    response_node,
    route_after_agent,
)
from app.ai.agents.state import CareerAgentState
from app.ai.agents.tools import ToolContext


def build_career_agent_graph(
    *,
    llm_client: AgentLLMClient,
    tool_ctx: ToolContext,
):
    """Compile the CareerAgentState StateGraph with bounded tool-calling loop."""
    graph = StateGraph(CareerAgentState)

    graph.add_node("agent", make_agent_node(llm_client))
    graph.add_node("tools", make_tool_node(tool_ctx))
    graph.add_node("respond", response_node)

    graph.add_edge(START, "agent")
    graph.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "respond": "respond",
        },
    )
    graph.add_edge("tools", "agent")
    graph.add_edge("respond", END)

    return graph.compile()
