from typing import List, Literal
from pydantic import BaseModel, Field


class CodeIssue(BaseModel):
    line_number: int = Field(
        ...,
        ge=1,
        description="The 1-based line number where the issue occurs.",
    )
    severity: Literal["low", "medium", "high", "critical"] = Field(
        ...,
        description="Severity level of the bug, security flaw, or code smell.",
    )
    category: Literal["bug", "security", "performance", "maintainability"] = Field(
        ...,
        description="Primary category of the issue.",
    )
    explanation: str = Field(
        ...,
        description="Concise technical explanation of why this is a problem.",
    )
    suggested_fix: str = Field(
        ...,
        description="Concrete code change or fix to resolve the issue.",
    )


class CodeReviewResult(BaseModel):
    summary: str = Field(
        ...,
        description="One-sentence overview of the code's overall quality.",
    )
    issues: List[CodeIssue] = Field(
        default_factory=list,
        description="List of identified issues. Must be empty if the code is clean.",
    )
    is_clean: bool = Field(
        ...,
        description="True if no real bugs, security flaws, or critical issues exist.",
    )