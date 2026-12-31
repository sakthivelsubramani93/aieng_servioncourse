# FDE Day 29 - Demo Preparation

| Deliverable | File |
|---|---|
| Deck (notes = script) | `demo/CXone_Assistant_Demo.pptx` |
| 9:35 script | `demo/demo_script.md` |
| Live scenario and checklist | `demo/runbook.md` |
| Architecture | `demo/architecture_walkthrough.md` |
| Contributions (fill in) | `demo/contributions.md` |
| Value and metrics | `demo/value_and_metrics.md` |
| Limitations | `docs/limitations.md` |

```bash
pip install -r requirements.txt
python validate.py
python preflight.py 5
uvicorn app.main:create_app --factory
```
