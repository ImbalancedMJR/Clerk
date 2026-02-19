# Core Concepts — A Learning Guide

This document explains the key ideas behind Clerk so you understand
not just *what* the code does, but *why* it's designed this way.

---

## 1. What is a "Local LLM"?

A **Large Language Model (LLM)** is a neural network trained on text.
When we say "local", we mean it runs on your own machine — no cloud, no API calls.

**Why local for the clerk?**
- Free (no per-token cost for routine work)
- Private (your file contents never leave your machine)
- Fast for simple tasks (no network latency)
- Always available (no internet required)

**The tradeoff**: Local models are smaller (7B parameters vs 200B+),
so they're less capable. That's fine — Clerk doesn't need to be smart,
it needs to be reliable and follow rules.

### Ollama

[Ollama](https://ollama.com) is the runtime that manages local LLMs.
Think of it as a local server that:
- Downloads and stores models
- Runs them efficiently on your hardware (CPU or GPU)
- Exposes a simple REST API (`http://localhost:11434`)

You talk to Ollama over HTTP, same way you'd talk to any web API.

---

## 2. What is "Tool Calling" / "Function Calling"?

Modern LLMs can be trained to output **structured tool calls** instead of
just text. This is how Clerk works:

```
Instead of this:
  User: "List my documents"
  LLM: "Sure! Here are your documents: ..."  (hallucinated)

We get this:
  User: "List my documents"
  LLM: {"tool": "list_directory", "args": {"path": "D:/documents"}}
  [System executes tool, returns real results]
  LLM: "Here are your documents: [real file list]"
```

The LLM doesn't execute anything — it just decides **which tool to call**
and **what arguments to pass**. Our Python code does the actual work.

This is the fundamental pattern:
1. User speaks naturally
2. LLM translates to a tool call
3. Python executes the tool (with permission checks)
4. Result goes back to the LLM
5. LLM formats a response for the user

---

## 3. What are "Embeddings"?

Embeddings are a way to convert text into numbers (vectors) so that
**similar text has similar numbers**.

```
"Meeting notes from January"  → [0.23, 0.87, 0.12, ...]
"January meeting summary"     → [0.25, 0.85, 0.14, ...]  ← very similar!
"Python tutorial on loops"    → [0.91, 0.03, 0.76, ...]  ← very different
```

We use embeddings for **semantic search** in the index:
- When you search "meeting notes", we find files about meetings
  even if they don't contain the exact words "meeting notes"
- This is better than simple keyword search

**Local embedding models** are tiny (< 500MB) and fast.
They run alongside the main LLM via Ollama or a Python library.

---

## 4. What is the "Index"?

The index is Clerk's **memory**. Without it, every session starts from zero.

Think of it like a library card catalog:
- Each file you work with gets a "card" (entry)
- The card has: file path, summary, tags, last modified date
- The cards are searchable by meaning (via embeddings)

Over time, the index grows and Clerk gets better at finding relevant
context for your requests.

### Why not just search the filesystem?

Filesystem search is **keyword-only** and **slow** for large drives.
The index pre-processes files so searches are:
- Semantic (understands meaning, not just keywords)
- Fast (searching vectors is O(1) with approximate nearest neighbors)
- Rich (includes summaries, not just filenames)

---

## 5. What is "Escalation"?

Escalation is when Clerk decides a task is beyond its ability and
sends it to a more powerful model (Claude Opus) via API.

**Key insight**: The *local* model decides when to escalate.
It's trained (via system prompt) to recognize its limits:

| Task Type | Handle Locally? | Escalate? |
|---|---|---|
| Move a file | ✅ Yes | No |
| List a directory | ✅ Yes | No |
| Summarize 1 short file | ✅ Yes | No |
| Write a project proposal | No | ✅ Yes |
| Analyze complex code | No | ✅ Yes |
| Categorize 50 documents | No | ✅ Yes |

When escalating, Clerk doesn't just forward your message.
It **builds a professional prompt** for Opus that includes:
1. The specific task
2. Relevant files from the index
3. Context about your workspace
4. Format instructions for the response

This means Opus gets high-quality context without you having to
manually copy-paste files.

---

## 6. What is "TOML"?

TOML is a configuration file format. It's like JSON but human-friendly:

```toml
# This is a comment
[section]
key = "value"
number = 42
list = ["a", "b", "c"]
enabled = true
```

We use TOML for all configuration because:
- It's easy to read and edit by hand
- Python has built-in TOML support (`tomllib`)
- It supports comments (JSON doesn't)
- It's less error-prone than YAML

---

## 7. What is "ChromaDB"?

ChromaDB is a **vector database** — a database optimized for storing
and searching embeddings. It runs **embedded** inside your Python process
(no separate server needed).

```python
# Simplified example
collection.add(
    documents=["Meeting notes from January project review"],
    ids=["file_001"]
)

results = collection.query(
    query_texts=["January meetings"],
    n_results=5
)
# Returns file_001 because it's semantically similar
```

---

## 8. What is "Ollama" + Python interaction?

Ollama runs as a local HTTP server. Your Python code talks to it like any API:

```python
import httpx  # or requests

response = httpx.post("http://localhost:11434/api/chat", json={
    "model": "qwen2.5:7b",
    "messages": [
        {"role": "system", "content": "You are a file clerk..."},
        {"role": "user", "content": "List my documents"}
    ],
    "tools": [...]  # Tool definitions
})
```

The `ollama` Python package wraps this into a cleaner interface,
but underneath it's just HTTP calls to localhost.

---

## 9. Development Workflow

As you build Clerk, here's the order things will come together:

1. **Config first** — define permissions and settings
2. **Brain second** — get basic Ollama communication working
3. **One tool** — start with `list_directory`, get the full loop working
4. **More tools** — add remaining file operations
5. **Index** — add SQLite storage, then embeddings
6. **Escalation** — add Opus API integration
7. **UI polish** — make the terminal interface nice
8. **Testing** — add tests for permission enforcement

Each step builds on the previous. You'll have a working (if limited)
system after step 3.

---

## 10. Key Python Libraries You'll Learn

| Library | Purpose | Why this one |
|---|---|---|
| `ollama` | Talk to local LLM | Official Ollama Python client |
| `anthropic` | Talk to Claude Opus | Official Anthropic SDK |
| `chromadb` | Vector database | Embedded, no server needed |
| `rich` | Terminal UI | Beautiful output, easy to use |
| `tomllib` | Read TOML config | Built into Python 3.11+ |
| `sqlite3` | Metadata storage | Built into Python, no install |
| `pathlib` | File path handling | Built into Python, safer than strings |
| `httpx` | HTTP client | Modern async-capable alternative to requests |
| `pydantic` | Data validation | Type-safe configs and tool parameters |
