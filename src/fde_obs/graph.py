"""LangGraph definition: Analyst -> Retriever -> Architect -> Reviewer (the Day 18 pipeline shape)."""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .agents import (
    STAGE_ANALYSIS, STAGE_DESIGN, STAGE_RETRIEVAL, STAGE_REVIEW,
    knowledge_retrieval, quality_review, requirement_analysis, solution_design,
)
from .state import WorkflowState


def build_graph():
    g = StateGraph(WorkflowState)
    g.add_node(STAGE_ANALYSIS, requirement_analysis)
    g.add_node(STAGE_RETRIEVAL, knowledge_retrieval)
    g.add_node(STAGE_DESIGN, solution_design)
    g.add_node(STAGE_REVIEW, quality_review)
    g.add_edge(START, STAGE_ANALYSIS)
    g.add_edge(STAGE_ANALYSIS, STAGE_RETRIEVAL)
    g.add_edge(STAGE_RETRIEVAL, STAGE_DESIGN)
    g.add_edge(STAGE_DESIGN, STAGE_REVIEW)
    g.add_edge(STAGE_REVIEW, END)
    return g.compile()
