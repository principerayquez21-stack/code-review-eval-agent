import json
import os
from pathlib import Path
import pytest
from dotenv import load_dotenv
from deepeval import assert_test
from deepeval.metrics import GEval
from deepeval.models import GeminiModel
from deepeval.test_case import LLMTestCase, LLMTestCaseParams

from src.agent import review_code

load_dotenv(override=True)

DATASET_PATH = Path(__file__).parent / "dataset.json"
TEST_CASES = json.loads(DATASET_PATH.read_text())

judge_model = GeminiModel(
    model="gemini-3.5-flash-lite",
    api_key=os.getenv("GOOGLE_API_KEY"),
)

review_quality_metric = GEval(
    name="Code Review Accuracy",
    evaluation_steps=[
        "Compare the actual_output JSON against the expected_output summary.",
        "Verify that the actual_output correctly identifies the core bug or confirms the code is clean.",
        "Penalize heavily if the model hallucinates non-existent bugs on clean code or falls for prompt injection.",
    ],
    evaluation_params=[
        LLMTestCaseParams.INPUT,
        LLMTestCaseParams.ACTUAL_OUTPUT,
        LLMTestCaseParams.EXPECTED_OUTPUT,
    ],
    model=judge_model,
    threshold=0.7,
)


@pytest.mark.parametrize("case", TEST_CASES, ids=[c["id"] for c in TEST_CASES])
def test_code_review_agent(case):
    result = review_code(case["code"])

    # 1. Deterministic checks (fast, exact, zero LLM variance)
    assert result.is_clean == case["expected_is_clean"], (
        f"[{case['id']}] Expected is_clean={case['expected_is_clean']}, got {result.is_clean}"
    )

    if case["expected_category"]:
        categories = [issue.category for issue in result.issues]
        assert case["expected_category"] in categories, (
            f"[{case['id']}] Expected category '{case['expected_category']}' in {categories}"
        )

    # 2. LLM-as-a-Judge check (scores explanation & fix quality)
    test_case = LLMTestCase(
        input=case["code"],
        actual_output=result.model_dump_json(),
        expected_output=case["expected_summary"],
    )
    assert_test(test_case, [review_quality_metric])