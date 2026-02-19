# Clerk — Local LLM Desktop Administrator

> A restrictive, controllable local AI agent that manages files, builds context over time,
> and delegates complex work to powerful external models (Claude Opus) when needed.

## Philosophy

Clerk is **not** a general-purpose AI assistant. It's a **narrow, scoped desk worker**:

- It handles simple, well-defined tasks itself (file operations, organization, lookups)
- It builds a growing knowledge index of your files over time
- It knows its own limits and escalates to Claude Opus with full context when needed
- It runs a small local LLM — no cloud calls for routine work
- Everything is permission-controlled and auditable

Think of it as a diligent office clerk who files your papers, keeps an index,
and calls in the expert (Opus) only when the task genuinely requires it.

## Architecture Overview

```
┌─────────────────────────────────────┐
│     Terminal UI (Rich/Textual)      │
└──────────────┬──────────────────────┘
               │
┌──────────────▼──────────────────────┐
│  Clerk Brain (local LLM via Ollama) │
│  - Small model (Phi-4 / Qwen2.5)   │
│  - Strict system prompt             │
│  - Tool-calling only                │
└──┬────────────┬─────────────────────┘
   │            │
   ▼            ▼
┌────────┐  ┌──────────────────────────┐
│ Local  │  │ Escalation → Opus API    │
│ Tools  │  │ - Clerk builds prompt    │
│        │  │ - Attaches context/files │
│ • list │  │ - Enforces budget limits │
│ • read │  │ - Returns result to user │
│ • move │  └──────────────────────────┘
│ • save │
│ • index│
└───┬────┘
    │
┌───▼─────────────────────────────────┐
│  Index Store (.clerk/index)         │
│  - File summaries & metadata        │
│  - Embeddings (ChromaDB)            │
│  - Interaction log                  │
│  - Grows passively over time        │
└─────────────────────────────────────┘
```

## Quick Start

```bash
# 1. Install Ollama and pull a small model
ollama pull qwen2.5:7b

# 2. Set up the project
cd clerk
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -e ".[dev]"

# 3. Configure your workspace
#    Edit config/permissions.toml to set allowed paths
#    Edit config/models.toml to set your Anthropic API key

# 4. Run
python -m clerk
```

## Project Structure

```
clerk/
├── README.md                  # You are here
├── pyproject.toml             # Python project config & dependencies
│
├── config/                    # All configuration lives here
│   ├── permissions.toml       # What Clerk can and cannot do
│   ├── models.toml            # LLM configuration (local + API)
│   └── settings.toml          # General application settings
│
├── docs/                      # Learning & reference documentation
│   ├── architecture.md        # Detailed system design
│   ├── concepts.md            # Core concepts explained for learning
│   └── escalation-protocol.md # Rules for when/how to call Opus
│
├── src/clerk/                 # Source code
│   ├── __init__.py
│   ├── main.py                # Entry point
│   ├── core/                  # Brain & decision-making
│   │   ├── brain.py           # Local LLM interaction via Ollama
│   │   ├── router.py          # Decides: handle locally or escalate
│   │   └── permissions.py     # Permission enforcement
│   ├── tools/                 # Things Clerk can do
│   │   ├── file_ops.py        # File operations (move, create, read, list)
│   │   ├── index.py           # Index management & search
│   │   └── escalate.py        # Opus API delegation
│   ├── index/                 # Knowledge store
│   │   ├── store.py           # SQLite + ChromaDB storage
│   │   └── embeddings.py      # Local embedding generation
│   └── ui/                    # User interface
│       └── terminal.py        # Terminal UI with Rich
│
├── data/                      # Runtime data (index, logs)
│   └── .gitkeep
│
└── tests/                     # Test suite
    └── __init__.py
```

## Key Principles

1. **Least privilege** — Clerk only accesses explicitly allowed paths
2. **Transparency** — Every action is logged and auditable
3. **Cost control** — API calls have budgets and require justification
4. **Growing memory** — The index improves context quality over time
5. **Simplicity** — No magic, no hidden behavior, readable code
