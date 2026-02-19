# Contributing & Git Rules

> Personal rules book for working on Clerk.
> Follow these every time. No exceptions. They'll become second nature.

---

## The One Rule That Matters Most

> **Never commit secrets.** No API keys, no passwords, no personal paths.
> If you accidentally commit a secret, consider it compromised — rotate it immediately.

---

## Pre-Commit Checklist

Run through this **every time** before you commit:

### 1. Security Check
- [ ] No API keys in any file (search for `sk-ant`, `api_key =`, `password`)
- [ ] No personal file paths that reveal your identity/system
- [ ] `.env` file is NOT staged (should be in `.gitignore`)
- [ ] Config files use placeholders, not real values

### 2. Code Check
- [ ] Code runs without crashing (`python -m clerk` starts up)
- [ ] No debug `print()` statements left behind
- [ ] No commented-out blocks of dead code (remove or keep with a `# TODO:` reason)
- [ ] Imports are clean (no unused imports)

### 3. Files Check
- [ ] Only intended files are staged (`git status` — review every file)
- [ ] No junk files (`.pyc`, `__pycache__`, IDE files, temp files)
- [ ] No large binary files (images, databases, zips)
- [ ] `.gitignore` covers generated/personal files

### 4. Quality Check
- [ ] Changed code has comments explaining *why* (not just *what*)
- [ ] New functions have docstrings
- [ ] Variable names make sense to someone reading for the first time

### 5. Commit Message
- [ ] Message describes WHAT changed and WHY
- [ ] Uses present tense ("Add file reader" not "Added file reader")
- [ ] First line is under 50 characters (summary)
- [ ] If complex, has a blank line then longer description

---

## Git Workflow

### Daily Flow

```
1. Check status          →  git status
2. Review changes        →  git diff
3. Stage specific files  →  git add <file>       (NOT git add .)
4. Run checklist above
5. Commit                →  git commit -m "message"
6. Push                  →  git push
```

### Golden Rules

1. **Commit often, push often.** Small commits are easier to understand and revert.

2. **Never use `git add .` blindly.** Always review what you're staging.
   Use `git status` first, then `git add <specific-file>`.

3. **Each commit = one logical change.** Don't mix "fix bug" with "add feature" in one commit.

4. **Write commits for future-you.** In 6 months you'll wonder "why did I change this?"
   The commit message is your answer.

5. **When in doubt, don't commit.** Ask, research, or `git stash` to save work temporarily.

---

## Commit Message Format

### Quick commits (most of the time):
```
git commit -m "Add file size validation to permissions"
```

### Detailed commits (for significant changes):
```
git commit -m "Add escalation budget tracking

Track daily and monthly API spending in escalation_log.jsonl.
Refuse API calls when budget is exceeded.
Budget resets at midnight (daily) and 1st of month (monthly)."
```

### Commit Prefixes (optional but helpful)

Use a short prefix to categorize:

| Prefix | When to use | Example |
|---|---|---|
| `Add` | New feature or file | `Add index search tool` |
| `Fix` | Bug fix | `Fix path check on Windows` |
| `Update` | Change existing feature | `Update permissions config format` |
| `Remove` | Delete code or feature | `Remove unused router heuristics` |
| `Docs` | Documentation only | `Docs: explain embedding concept` |
| `Refactor` | Restructure without changing behavior | `Refactor tool registry to use decorators` |
| `Config` | Configuration change | `Config: add .xlsx to readable types` |
| `Test` | Add or fix tests | `Test: add permission boundary tests` |

---

## Branch Strategy (keep it simple for now)

You're solo, so keep it minimal:

- **`main`** — working code only. Should always run.
- **`dev`** (optional) — work in progress. Merge to main when stable.

When you're more comfortable, you can adopt feature branches:
```
git checkout -b feature/add-chroma-search
# ... work ...
git checkout main
git merge feature/add-chroma-search
```

But for now, working directly on `main` with frequent small commits is fine.

---

## Emergency Procedures

### "I committed a secret!"
```bash
# 1. Remove the secret from the file
# 2. Commit the fix
git add <file>
git commit -m "Remove exposed API key"
git push

# 3. IMMEDIATELY rotate the secret
#    (generate a new API key, invalidate the old one)

# 4. If it was pushed to GitHub, the old key is in git history
#    forever. Always rotate, even if you force-push.
```

### "I committed the wrong file!"
```bash
# Undo the LAST commit but keep changes:
git reset --soft HEAD~1

# Now re-stage only what you want:
git add <correct-files>
git commit -m "correct message"
```

### "I want to undo changes to a file!"
```bash
# Discard all changes to a specific file (can't undo this!):
git checkout -- <file>

# Or stash everything (saves it for later):
git stash
```

### "I messed up and don't know what happened!"
```bash
# See what state you're in:
git status
git log --oneline -10

# If really stuck, don't panic. Ask for help before running
# destructive commands like git reset --hard.
```

---

## Files That Should NEVER Be Committed

These are handled by `.gitignore`, but know why:

| File/Pattern | Why |
|---|---|
| `.env` | Contains secrets (API keys) |
| `*.key`, `*.pem` | Cryptographic keys |
| `data/index.db` | Your personal file index |
| `data/chroma/` | Your personal embeddings |
| `data/clerk.log` | Your personal usage log |
| `data/escalation_log.jsonl` | Your API usage (contains costs) |
| `__pycache__/` | Python bytecode (auto-generated) |
| `.venv/` | Virtual environment (huge, machine-specific) |
| `node_modules/` | Same idea for JS    |

---

## Setting Up a New Machine

If you ever need to set up Clerk on a fresh machine:

```bash
# 1. Clone the repo
git clone https://github.com/YOUR_USERNAME/clerk.git
cd clerk

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate

# 3. Install dependencies
pip install -e ".[dev]"

# 4. Set up your local config
#    Copy and edit config files with YOUR paths and API key
#    Set environment variable:
$env:ANTHROPIC_API_KEY = "your-key-here"

# 5. Install Ollama + pull model
ollama pull qwen2.5:7b

# 6. Run
python -m clerk
```
