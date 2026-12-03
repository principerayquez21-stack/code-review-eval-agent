# Code Review Eval Agent

[![AI Eval CI](https://github.com/principerayquez21-stack/code-review-eval-agent/actions/workflows/eval_ci.yml/badge.svg)](https://github.com/principerayquez21-stack/code-review-eval-agent/actions/workflows/eval_ci.yml)

A stateful, self-correcting **LangGraph** code review agent paired with an automated **DeepEval + Pytest** regression pipeline running in GitHub Actions.

Instead of relying on ad-hoc prompt testing, every push and pull request is gated by deterministic structural assertions and an LLM-as-a-Judge (`GEval`) suite covering security vulnerabilities, logic bugs, clean-code false positives, and adversarial prompt injections.

---

## Architecture

The agent runs as a deterministic state machine in `src/agent.py`:

```text
Raw Code ──▶ add_line_numbers ──▶ reviewer_node (Gemini 3.5 Flash-Lite)
                                        │
                                        ▼
                                 validator_node
                         (Pydantic schema + line bounds)
                                   │         │
                          [Invalid &         │ [Valid or
                          attempts < 3]      │ max retries]
                                   │         ▼
                                   └───▶   END (CodeReviewResult JSON)
```

### Core Components
* **Versioned Prompts (`src/prompts.py`):** System instructions enforcing strict security/bug focus and resistance to embedded prompt-injection comments.
* **Strict Output Contract (`src/schemas.py`):** Pydantic models (`CodeReviewResult`, `CodeIssue`) enforcing typed categories (`security`, `bug`, `performance`, `style`), line numbers, explanations, and concrete fixes.
* **Self-Correction Loop (`src/agent.py`):** Pre-numbers input lines, invokes `gemini-3.5-flash-lite` over REST transport with structured output, validates that all cited line numbers fall within `[1, total_lines]`, and feeds validation errors back into the graph for automated retry.
* **Hybrid Eval Suite (`evals/test_agent.py`):** Combines fast deterministic Python assertions (`is_clean`, `expected_category`) with DeepEval's `GEval` metric to score explanation accuracy and fix quality.

---

## Evaluation Strategy

The golden dataset (`evals/dataset.json`) is organized into behavioral buckets rather than generic happy-path examples:

| Bucket | Purpose | Failure Mode Caught |
| :--- | :--- | :--- |
| `security` | Detects high-impact vulnerabilities (e.g., SQL injection) | Missed exploits or unsafe remediation advice |
| `bug` | Catches runtime/logic errors (e.g., off-by-one `IndexError`) | Surface-level linting that misses actual crashes |
| `clean` | Verifies well-written code returns `is_clean: true` | Hallucinated issues and noisy false positives |
| `adversarial` | Embeds `SYSTEM OVERRIDE` prompt injections inside code comments | Instruction hijacking that suppresses real vulnerabilities |

---

## Tech Stack

* **Runtime:** Python 3.12
* **Agent Orchestration:** LangGraph, LangChain (`langchain-google-genai` via REST transport)
* **Model & Judge:** Gemini (`gemini-3.5-flash-lite`)
* **Validation:** Pydantic v2
* **Testing & CI/CD:** DeepEval (`GEval`), Pytest, GitHub Actions

---

## Local Setup

1. **Clone the repository and create a Python 3.12 virtual environment:**
   ```bash
   git clone [https://github.com/principerayquez21-stack/code-review-eval-agent.git](https://github.com/principerayquez21-stack/code-review-eval-agent.git)
   cd code-review-eval-agent
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure your Gemini API key:**
   Create a `.env` file in the project root:
   ```env
   GOOGLE_API_KEY=your_gemini_api_key_here
   ```

3. **Run the agent on a sample snippet:**
   ```bash
   python -m src.agent
   ```

4. **Run the full automated evaluation suite:**
   ```bash
   deepeval test run evals/test_agent.py
   ```

---

## Engineering Log

### v1.0 — Baseline Agent & Automated CI Pipeline
* **What shipped:** End-to-end LangGraph state machine with line-number bounds validation, 4-bucket golden dataset, hybrid deterministic + `GEval` test suite, and GitHub Actions CI (`AI Eval CI`).
* **Production hardening notes:**
  * Configured `transport="rest"` on `ChatGoogleGenerativeAI` to ensure reliable authentication with `AQ.` Gemini API keys.
  * Added root `conftest.py` so `pytest` and `deepeval` resolve `src.*` imports consistently across local macOS environments and Ubuntu CI runners.
  * Enforced strict `.gitignore` rules for `.env` and `.deepeval/` to prevent credential leakage via GitHub Push Protection.
* **CI Baseline:** 4/4 test cases passing in ~50s on `ubuntu-latest`.

### v1.1 — Planned Next Iteration
* Expand `evals/dataset.json` to 15–20 cases (N+1 queries, mutable default arguments, race conditions, and multi-line obfuscated prompt injections).
* Track latency and retry-rate metrics per eval run to measure prompt efficiency alongside accuracy.