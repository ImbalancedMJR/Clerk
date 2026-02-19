# Pre-Commit Checklist (Quick Reference)

Print this. Pin it next to your monitor. Use it every time.

```
Before every git commit:

  SECURITY
  [ ] Searched for "sk-ant", "api_key", "password" — none found
  [ ] No personal paths (C:\Users\MyName\...)
  [ ] .env is not staged

  FILES
  [ ] Ran: git status (reviewed every file listed)
  [ ] Only intended files are staged
  [ ] No __pycache__, .pyc, or temp files

  CODE
  [ ] It runs: python -m clerk
  [ ] No leftover print() debugging
  [ ] New code has comments/docstrings

  COMMIT
  [ ] Message says WHAT and WHY
  [ ] One logical change per commit
  
  Then:
  git commit -m "clear, present-tense message"
  git push
```
