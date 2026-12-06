# Contributing

Set up Python 3.12 or newer and install the development dependencies using the README. Run the same checks as CI from the repository root.

```sh
python -m ruff check .
python -m ruff format --check .
python -m mypy --strict src tests examples
python -m pytest
```

Keep pull requests focused. Describe observable changes and the checks you ran. Add offline tests for behavior changes. The live endpoint test in `tests/test_live.py` runs only with `AGENT_HARNESS_LIVE=1`. Use synthetic task data and mock live endpoint calls.
