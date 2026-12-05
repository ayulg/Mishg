# Setup and commands (Windows PowerShell, from the repository root)

Python 3.11 or newer (write the exact version you use in docs/DATA_NOTES.md).

```
py --version
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

| Task | Command |
|---|---|
| Validate data files | `python scripts/validate_data.py` |
| Release gate (fails while anything is blocked, unverified, draft or has no approved directory row) | `python scripts/validate_data.py --release` |
| Run all tests | `python -m pytest -q` |
| Dashboard demo (synthetic data) | `python scripts/aggregate.py` |
| Directory -> draft AI knowledge records | `python scripts/export_directory_for_knowledge.py` |
| Try the contract test on the reference server | terminal 1: `python tests/mock_triage_server.py` ; terminal 2: `$env:TRIAGE_URL="http://127.0.0.1:8765/api/triage"; python -m pytest tests/test_triage_service_contract.py -q` |

"Validation passes" is not "allowed to publish": only `--release` passing means that.
