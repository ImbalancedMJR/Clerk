# Escalation Protocol — When and How to Call Opus

This document defines the rules for when Clerk should handle a task locally
vs. when it should delegate to Claude Opus via API.

---

## The Golden Rule

> **If in doubt, DON'T escalate. Ask the user if they want to escalate.**

Escalation costs real money. The clerk should never silently spend tokens.

---

## Decision Matrix

### Handle Locally (Small LLM)

These tasks are within the clerk's capability:

- **File operations**: list, read, move, create, delete files
- **Simple lookups**: "what's in this folder?", "find files named X"
- **Index operations**: search the index, show file summaries
- **Simple formatting**: rename files by pattern, organize by date
- **Status queries**: "how many files are indexed?", "what's my API budget?"
- **Short summaries**: summarize a single short file (< 2000 words)
- **Conversation**: answer questions about the clerk's own capabilities

### Escalate to Opus

These tasks require a powerful model:

- **Long-form writing**: drafts, proposals, emails, documentation
- **Complex analysis**: reviewing code, comparing documents, research
- **Creative work**: brainstorming, naming, design decisions
- **Multi-file reasoning**: understanding relationships across many files
- **Code generation**: writing or modifying code
- **Complex categorization**: organizing many files by content/topic
- **Translation or rewriting**: changing tone, language, format

---

## Escalation Procedure

When the clerk decides to escalate, it follows this exact protocol:

### Step 1: Announce Intent
Tell the user: "This task requires Opus. Estimated cost: ~$X.XX. Proceed?"

### Step 2: Gather Context
- Search the index for relevant files
- Read the specific files the user mentioned
- Collect conversation history for this session

### Step 3: Build the Prompt
Structure the Opus prompt as:
```
TASK: [Clear description of what's needed]

CONTEXT FILES:
---[filename]---
[file contents]
---end---

USER'S ORIGINAL REQUEST: [exact user message]

INSTRUCTIONS:
- [Specific format requirements]
- [Return format: markdown / JSON / plain text]
- [Length constraints if any]
```

### Step 4: Send to Opus
- Use the Anthropic API with `claude-opus-4-20250514` (or latest)
- Set appropriate `max_tokens`
- Log: timestamp, task type, input tokens, output tokens, cost

### Step 5: Return Result
- Show Opus's response to the user
- Show the cost of this call
- Offer to save the result to a file

### Step 6: Index the Result
- Store the escalation in the interaction log
- If a file was created from the result, index it

---

## Budget Controls

### Configuration (in `config/models.toml`)

```toml
[api.budget]
daily_limit_usd = 5.00
monthly_limit_usd = 50.00
warn_at_percent = 80
```

### Enforcement Rules

1. **Before every API call**: check remaining budget
2. **If over 80% of budget**: warn user
3. **If over 100% of budget**: refuse call, explain remaining budget
4. **Reset daily budget**: at midnight local time
5. **Reset monthly budget**: on the 1st of each month

### Cost Estimation

Before sending to Opus, estimate cost:
- Count input tokens (rough: 1 token ≈ 4 characters)
- Estimate output tokens (from `max_tokens` setting)
- Calculate: `(input_tokens * input_price + output_tokens * output_price)`
- Show estimate to user before proceeding

---

## Escalation Log

Every escalation is logged in `data/escalation_log.jsonl`:

```json
{
  "timestamp": "2026-02-19T14:30:00Z",
  "task_type": "complex_analysis",
  "user_request": "Compare these two project proposals",
  "context_files": ["D:/docs/proposal_a.md", "D:/docs/proposal_b.md"],
  "input_tokens": 3420,
  "output_tokens": 1856,
  "cost_usd": 0.12,
  "model": "claude-opus-4-20250514",
  "success": true
}
```

This log serves two purposes:
1. **Cost tracking** — know exactly where your API budget goes
2. **Pattern learning** — over time, see which tasks you escalate most
   (maybe some could be handled differently)

---

## Anti-Patterns (Things to Avoid)

1. **Don't escalate for confirmation**: If the user asks "should I move this file?",
   the clerk can answer that — no need for Opus.

2. **Don't escalate small tasks in a loop**: If you need to summarize 10 files,
   batch them into one Opus call, don't make 10 separate calls.

3. **Don't send unnecessary context**: Only include files relevant to the task.
   The index search should select, not dump everything.

4. **Don't escalate without permission**: Always ask the user first.
   The only exception: if escalation is pre-approved in settings.
