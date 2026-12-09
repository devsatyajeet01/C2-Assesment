"""Compiled LangGraph for the knowledge agent."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from langgraph.graph import END, StateGraph

from app.agent.context import AgentRuntime
from app.agent.nodes import (
    answer_node,
    grade_node,
    refuse_node,
    retrieve_node,
    rewrite_node,
    route_node,
)
from app.agent.state import AgentState


def _after_route(state: AgentState) -> Literal["retrieve", "refuse_out"]:
    if state.get("status") == "refused":
        return "refuse_out"
    return "retrieve"


def _after_grade(state: AgentState) -> Literal["compose_answer", "rewrite", "refuse_out"]:
    if state.get("grade_passed"):
        return "compose_answer"
    if state.get("rewrite_count", 0) < 1:
        return "rewrite"
    return "refuse_out"


def build_agent_graph(runtime: AgentRuntime):
    def route(state: AgentState) -> AgentState:
        return route_node(state, runtime)

    def retrieve(state: AgentState) -> AgentState:
        return retrieve_node(state, runtime)

    def grade(state: AgentState) -> AgentState:
        return grade_node(state, runtime)

    def rewrite(state: AgentState) -> AgentState:
        return rewrite_node(state, runtime)

    def compose_answer(state: AgentState) -> AgentState:
        return answer_node(state, runtime)

    def refuse_out(state: AgentState) -> AgentState:
        return refuse_node(state, runtime)

    graph = StateGraph(AgentState)
    graph.add_node("route", route)
    graph.add_node("retrieve", retrieve)
    graph.add_node("grade", grade)
    graph.add_node("rewrite", rewrite)
    graph.add_node("compose_answer", compose_answer)
    graph.add_node("refuse_out", refuse_out)

    graph.set_entry_point("route")
    graph.add_conditional_edges(
        "route", _after_route, {"retrieve": "retrieve", "refuse_out": "refuse_out"}
    )
    graph.add_edge("retrieve", "grade")
    graph.add_conditional_edges(
        "grade",
        _after_grade,
        {
            "compose_answer": "compose_answer",
            "rewrite": "rewrite",
            "refuse_out": "refuse_out",
        },
    )
    graph.add_edge("rewrite", "retrieve")
    graph.add_edge("compose_answer", END)
    graph.add_edge("refuse_out", END)
    return graph.compile()


def write_graph_diagram(compiled, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    diagram = compiled.get_graph().draw_mermaid()
    path.write_text(diagram + "\n", encoding="utf-8")