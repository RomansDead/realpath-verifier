# Contributing

A case where RealPath gives the **wrong verdict** is more valuable than a feature request.

Please include:

- expected verdict (`PASS` / `FAIL` / `ERROR`) and exit code
- observed verdict, stdout/stderr, and exit code
- `realpath.yaml` (redact secrets)
- a minimal application that reproduces the problem
- Python version and OS
- in-process vs `execution.mode: server`

Most useful contributions:

- real execution-path failure fixtures
- tracer compatibility bugs (threads, Windows spawn, TestClient)
- framework compatibility bugs
- false PASS, false FAIL, or false ERROR reports

Keep the `realpath/` package generic. Example-specific names belong under `examples/` or tests.

```bash
pip install -e ".[dev]"
pytest
realpath doctor
```
