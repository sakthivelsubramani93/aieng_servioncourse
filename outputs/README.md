# Sample outputs

- `example_mock_run.json`: produced offline with the scripted **mock** provider. It exists to show the
  output format and the validate-then-retry behaviour (the `sentiment` case fails once, then succeeds).
  It is **not** real model output.
- Generate real outputs with a local model and commit them here:

```bash
python -m examples.run_samples --provider ollama      # -> outputs/sample_outputs_ollama.json
```
