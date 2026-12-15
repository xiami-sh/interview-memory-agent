# Interview Memory Agent

![Status](https://img.shields.io/badge/status-v0.1%20MVP-1F4E79?style=flat-square)
![Privacy](https://img.shields.io/badge/privacy-local--first-0F766E?style=flat-square)
![Framework](https://img.shields.io/badge/framework-LazyLLM%20adapter-4F46E5?style=flat-square)
![Tests](https://img.shields.io/badge/tests-28%20passed-15803D?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-0F766E?style=flat-square)

[简体中文](README.md) | English

> A privacy-first personal interview memory and agent system built with LazyLLM.

## Overview

What interview preparation usually lacks is not another question bank, but **your own context**: the projects you have built, the follow-up questions you keep missing, and the topics you keep forgetting.

Interview Memory Agent turns every interview, review and practice session into structured, searchable, reusable personal memory, then uses that memory to generate mock interview questions, review feedback and study plans. All data stays in a local SQLite database by default; external models are only called after explicit consent.

The current version is a **v0.1 MVP**: local CLI, SQLite storage, hybrid retrieval, offline agent workflows, privacy redaction, audit logging, and an optional LazyLLM backend.

## Why

- **Fragmented notes**: interview notes, reviews and questions are scattered across notes apps, chats and documents.
- **No personal context in generic LLMs**: general models know textbook answers, but not your projects, past answers or weak spots.
- **Privacy concerns**: interview notes often contain company names, roles, compensation, project details and personal identifiers.
- **Preparation is long-running**: the same topics appear across multiple interview rounds and need continuous capture, retrieval and spaced review.

## Design Principles

1. **Privacy-first**: local storage by default, no network by default; cloud model calls, exports and sync require explicit user action.
2. **Memory as structured asset**: memory is stored as schema-validated Memory Cards, not raw chat logs.
3. **Retrieval before generation**: agents retrieve personal memory before generating, so they do not invent experience.
4. **Human-in-the-loop**: users can view, edit, delete, rate and export every memory.
5. **Model-agnostic via LazyLLM**: offline mode works without any model; LazyLLM `OnlineChatModule` is optionally used for stronger generation.

## Memory Card

| Field | Description |
| --- | --- |
| `id` | Unique id (`mem_...`, auto-generated) |
| `type` | `interview_record` / `question_card` / `review` / `job_note` / `skill_profile` |
| `company` / `role` | Company and role |
| `round` | Interview round |
| `topics` | Topic tags such as Agent, RAG, tool calling, failure recovery |
| `questions` | Questions and follow-up chains |
| `answers` | Answer notes (optional) |
| `feedback` | Self review or interviewer feedback |
| `weak_points` | Key improvement points |
| `source` | `manual` / `markdown_import` / `json_import` / `mock_agent` / `review_agent` |
| `created_at` / `updated_at` | UTC ISO timestamps |
| `raw_text` | Raw text (optional) |

Example (`examples/sample_interview.md`):

```markdown
# Example Corp - LLM Agent Algorithm Intern - Round 1

topics: Agent, Tool Calling, Failure Recovery, Project Deep Dive

## Questions
1. Walk me through your Agent project. Why was it designed this way?
2. How does your system recover when a tool call fails?

## Feedback
- Background was too long; lead with the conclusion.

## Weak Points
- Answer structure
- Failure recovery
```

## Architecture

<p align="center">
  <a href="assets/architecture.svg">
    <img src="assets/architecture.svg" alt="Interview Memory Agent architecture" width="100%" />
  </a>
</p>

## Demo

<p align="center">
  <a href="assets/demo-terminal.svg">
    <img src="assets/demo-terminal.svg" alt="ima demo terminal output" width="100%" />
  </a>
</p>

## Quick Start

Requirements: Python 3.9+. Core features use only the standard library.

```bash
git clone https://github.com/xiami-sh/interview-memory-agent.git
cd interview-memory-agent

# Option A: install and use the ima command
python3 -m pip install -e .
ima --help

# Option B: run without installing
PYTHONPATH=. python3 -m interview_memory_agent.cli --help

# One-command demo (uses a temporary data directory)
ima demo
```

### 1. Record an interview

```bash
ima add --file examples/sample_interview.md
ima add --company "Example Corp" --role "LLM Agent Intern" --round "Round 1" \
  --topic "Agent,Tool Calling" --question "Walk me through your Agent project" \
  --feedback "Lead with the conclusion" --weak-point "Failure recovery,Metrics"
```

### 2. List and search

```bash
ima list
ima show <memory_id>
ima search "tool call failure recovery" --k 5
```

### 3. Mock interview, review and plan

```bash
# Offline mode: no API key required
ima mock --role "LLM Agent Intern" --round "Round 2" --focus "Tool Calling,Failure Recovery"
ima review <memory_id>
ima review <memory_id> --save   # save the review as a review Memory Card
ima plan --days 7
```

### 4. Job matching and spaced repetition

```bash
ima match --jd-file ./jd.md --role "LLM Agent Intern"
ima match --jd-text "Python, Agent, tool calling and RAG; evaluation experience preferred"

ima due
ima done <memory_id> --quality 5   # quality 0-5; >=3 means remembered

ima audit --tail 20
```

### 5. Export and delete

```bash
ima export --format markdown --output ./interview-memory-export
ima export --format json --output ./interview-memory-export-json
ima delete <memory_id> --yes
```

The default data directory is `~/.interview-memory-agent/`; override it with `--home <dir>` or `IMA_HOME`.

## Offline Retrieval Evaluation

The repository includes a fixed synthetic evaluation set `evaluation/retrieval_cases.json` (10 memory cards, 15 queries covering Agent, RAG, RL, CAD, databases, Prompt Cache, Judge and multi-turn sessions). It runs completely offline and requires no external model.

```bash
ima eval
ima eval --format json --min-recall5 0.9 --min-mrr 0.8
python3 scripts/evaluate_retrieval.py
```

Baseline results:

| Metric | Result |
| --- | ---: |
| MRR | 0.8833 |
| Recall@1 | 0.8000 |
| Recall@3 | 0.8667 |
| Recall@5 | 0.9333 |

The evaluation set is synthetic and meant for regression comparison and demonstration, not as a claim about real user distributions.

## Offline Mode and LazyLLM

- **Offline mode (default)**: deterministic local templates plus retrieved memory; no network requests.
- **LazyLLM mode (`--backend lazyllm`)**: calls external models via LazyLLM's `OnlineChatModule`. Requires `--allow-cloud` or `IMA_ALLOW_CLOUD=1`; otherwise the privacy guard blocks the call.
- Before any external call, emails, phone numbers, ID numbers and URLs in Memory Cards are redacted, and company names are anonymized to `[COMPANY]`. Every external call is recorded in local `audit.log`.

```bash
python3 -m pip install -e ".[lazyllm]"
ima mock --backend lazyllm --allow-cloud --model <model> --source <source> \
  --role "LLM Agent Intern" --focus "Failure recovery"
```

## Privacy and Security

- **Local-first**: SQLite database, retrieval index and audit log live under `IMA_HOME` on your machine.
- **Cloud consent gate**: LazyLLM backend cannot be created without `--allow-cloud` / `IMA_ALLOW_CLOUD=1`.
- **Redaction**: `privacy.redact_text` handles email, phone, ID card and URL; `redact_card` prepares external model context.
- **Delete and export**: single-card deletion plus full Markdown / JSON export.
- **Auditable**: external calls are written to `audit.log` with purpose, backend name, memory IDs and redaction counts.

## Project Structure

```text
interview-memory-agent/
├── README.md
├── README_EN.md
├── CONTRIBUTING.md
├── LICENSE
├── pyproject.toml
├── .github/
│   ├── ISSUE_TEMPLATE/
│   └── PULL_REQUEST_TEMPLATE.md
├── assets/
│   ├── architecture.svg
│   └── demo-terminal.svg
├── docs/
│   └── demo.md
├── evaluation/
│   └── retrieval_cases.json
├── examples/
│   └── sample_interview.md
├── scripts/
│   └── evaluate_retrieval.py
├── interview_memory_agent/
│   ├── models.py
│   ├── storage.py
│   ├── parsing.py
│   ├── retrieval.py
│   ├── privacy.py
│   ├── srs.py
│   ├── evaluation.py
│   ├── demo.py
│   ├── cli.py
│   └── agents/
│       ├── backend.py
│       ├── prompts.py
│       ├── interviewer.py
│       ├── reviewer.py
│       ├── planner.py
│       └── matcher.py
└── tests/                   # 28 unittest cases
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

28 tests pass, covering model validation, SQLite CRUD, redaction and privacy guards, hybrid retrieval ranking, offline evaluation (Recall@k / MRR), four offline agent workflows, SM-2 spaced repetition, demo command, end-to-end CLI flow, and explicit consent for LazyLLM calls.

## Roadmap

| Stage | Goal | Status |
| --- | --- | --- |
| v0.1 | Memory Card schema, SQLite storage, CLI add/list/delete/export | ✅ Done |
| v0.2 | Tag + keyword + local hashing-vector hybrid retrieval | ✅ Basic version done |
| v0.3 | Mock interviewer, review coach + LazyLLM adapter | ✅ MVP done (offline workflows + LazyLLM backend) |
| v0.4 | Study plan, job matching and spaced repetition | ✅ Done (study plan + job match + SM-2) |
| v0.5 | Local embedding / local model, encrypted storage, import/export | 🟡 Markdown/JSON import/export done; encryption and local model pending |
| v1.0 | Evaluation set and end-to-end privacy audit | 🟡 Offline retrieval evaluation done; privacy audit pending |

## Non-Goals

- No scraping of public interview content or unauthorized material.
- No cloud sync or shared memory by default.
- Not a replacement for real interview practice; it is a personal memory and review tool.
- No collection of data unrelated to interview preparation.

## Acknowledgements

- [LazyLLM](https://github.com/LazyAGI/LazyLLM): low-code LLM application framework used for the optional external model adapter.

## Contributing and Feedback

Feedback based on real usage is very welcome:

- 🐛 [Bug Report](https://github.com/xiami-sh/interview-memory-agent/issues/new?template=bug_report.md)
- 💡 [Feature Request](https://github.com/xiami-sh/interview-memory-agent/issues/new?template=feature_request.md)
- ❓ [Usage Question](https://github.com/xiami-sh/interview-memory-agent/issues/new?template=usage_question.md)

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening an issue or PR. Do not paste real interview notes, company-confidential information or personal data into issues; use anonymized examples.

## License

[MIT](LICENSE) © 2026 Sun Hao (xiami-sh)
