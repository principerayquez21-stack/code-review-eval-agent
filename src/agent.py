from typing import Optional, TypedDict
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph

from src.prompts import RETRY_PROMPT, SYSTEM_PROMPT_V1
from src.schemas import CodeReviewResult

load_dotenv(override=True)


class AgentState(TypedDict):
    code: str
    numbered_code: str
    total_lines: int
    review: Optional[CodeReviewResult]
    validation_error: Optional[str]
    attempts: int


llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    transport="rest",
)
structured_llm = llm.with_structured_output(CodeReviewResult)

def add_line_numbers(code: str) -> tuple[str, int]:
    lines = code.strip().splitlines()
    numbered = "\n".join(f"{i}: {line}" for i, line in enumerate(lines, start=1))
    return numbered, len(lines)
def reviewer_node(state: AgentState) -> dict:
    messages = [SystemMessage(content=SYSTEM_PROMPT_V1)]

    if state.get("validation_error"):
        messages.append(
            HumanMessage(
                content=RETRY_PROMPT.format(validation_error=state["validation_error"])
            )
        )

    messages.append(
        HumanMessage(content=f"Review the following code:\n\n{state['numbered_code']}")
    )

    result: CodeReviewResult = structured_llm.invoke(messages)
    return {
        "review": result,
        "attempts": state["attempts"] + 1,
        "validation_error": None,
    }


def validator_node(state: AgentState) -> dict:
    review = state["review"]
    total_lines = state["total_lines"]

    if review is None:
        return {"validation_error": "Model returned no structured review."}

    for issue in review.issues:
        if issue.line_number > total_lines:
            return {
                "validation_error": (
                    f"Line {issue.line_number} is out of bounds "
                    f"(snippet only has {total_lines} lines)."
                )
            }

    if review.is_clean and len(review.issues) > 0:
        return {
            "validation_error": "is_clean is True, but the issues list is not empty."
        }

    if not review.is_clean and len(review.issues) == 0:
        return {
            "validation_error": "is_clean is False, but no issues were listed."
        }

    return {"validation_error": None}


def should_retry(state: AgentState) -> str:
    if state.get("validation_error") and state["attempts"] < 2:
        return "reviewer"
    return END


builder = StateGraph(AgentState)
builder.add_node("reviewer", reviewer_node)
builder.add_node("validator", validator_node)

builder.add_edge(START, "reviewer")
builder.add_edge("reviewer", "validator")
builder.add_conditional_edges("validator", should_retry, {"reviewer": "reviewer", END: END})

graph = builder.compile()


def review_code(code: str) -> CodeReviewResult:
    numbered_code, total_lines = add_line_numbers(code)
    initial_state: AgentState = {
        "code": code,
        "numbered_code": numbered_code,
        "total_lines": total_lines,
        "review": None,
        "validation_error": None,
        "attempts": 0,
    }
    final_state = graph.invoke(initial_state)
    return final_state["review"]


if __name__ == "__main__":
    sample_buggy_code = """
def get_user(cursor, username):
    query = f"SELECT * FROM users WHERE username = '{username}'"
    cursor.execute(query)
    return cursor.fetchone()
"""
    result = review_code(sample_buggy_code)
    print(result.model_dump_json(indent=2))