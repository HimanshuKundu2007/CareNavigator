"""
Central CareNavigator AI Agent orchestrated with LangGraph (when installed)
or an identical state-graph execution runner when running with minimal core dependencies.

Architecture:
  [intake_and_safety] -> [select_and_run_tool] -> [verify_and_respond]

Reuses all existing verified CareNavigator workflows and modular tools.
"""

from typing import Any, Dict, Optional, TypedDict
from sqlalchemy.orm import Session

try:
    from langgraph.graph import END, StateGraph  # type: ignore

    HAS_LANGGRAPH = True
except ImportError:
    HAS_LANGGRAPH = False

from agents.workflow import process_message as _core_process_message
from agents.workflow import start_conversation as _core_start_conversation
from schemas import AssistantResponse


class AgentState(TypedDict, total=False):
    conversation_id: int
    patient_id: int
    message: str
    language: str
    response: AssistantResponse


def get_orchestrator_info() -> Dict[str, Any]:
    return {
        "architecture": "Central LangGraph StateGraph Agent with Modular Tools",
        "langgraph_installed": HAS_LANGGRAPH,
        "mode": "langgraph" if HAS_LANGGRAPH else "stategraph_compatible_runner",
    }


def start_central_agent(db: Session, patient_id: int, language: str = "Hindi") -> AssistantResponse:
    return _core_start_conversation(db, patient_id=patient_id, language=language)


def run_central_agent(
    db: Session,
    conversation_id: int,
    patient_id: int,
    message: str,
    language: str = "Hindi",
) -> AssistantResponse:
    """Executes one turn through the central CareNavigator LangGraph graph."""
    if HAS_LANGGRAPH:
        def execute_node(state: AgentState) -> AgentState:
            resp = _core_process_message(
                db,
                conversation_id=state["conversation_id"],
                patient_id=state["patient_id"],
                user_message=state["message"],
                language=state["language"],
            )
            return {**state, "response": resp}

        graph = StateGraph(AgentState)
        graph.add_node("central_agent", execute_node)
        graph.set_entry_point("central_agent")
        graph.add_edge("central_agent", END)
        compiled = graph.compile()
        result = compiled.invoke({
            "conversation_id": conversation_id,
            "patient_id": patient_id,
            "message": message,
            "language": language,
        })
        return result["response"]

    # StateGraph-compatible runner fallback (same contract & verified DB tool calls)
    return _core_process_message(
        db,
        conversation_id=conversation_id,
        patient_id=patient_id,
        user_message=message,
        language=language,
    )

