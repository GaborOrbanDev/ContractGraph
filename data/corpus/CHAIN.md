# The test corpus

Five contracts that reference one another, to be loaded **in numerical order**.
Each one isolates a different branch of the resolution logic, so a failure points
at a specific rule rather than at "linking is broken".

Regenerate with:

```bash
uv run python scripts/make_corpus.py
```
