# RealPath

**Prove your app actually did what the code says it did.**

RealPath is a runtime verification tool for Python applications.

Your tests can prove that a component works without proving that your application actually used it.

RealPath exercises configured scenarios through the application entrypoint and verifies both:

1. what the application actually did
2. which required or forbidden Python functions actually executed

> **Verify the path, not just the claim.**

```text
OwnerScope unit test         PASS
Normal API tests             PASS

GET /bob-as-alice            200        FAIL
OwnerScope.enforce calls     0          FAIL

REALPATH                     FAIL
```

Python ASGI applications are the supported target, with FastAPI/Starlette as the primary tested use case.

---

## What is RealPath?

RealPath verifies application invariants by exercising real application entrypoints and collecting independent runtime evidence about the Python code paths that handled them.

For a configured scenario, it asks:

> Did the expected behavior occur, and did the required/forbidden implementation paths actually participate in handling that scenario?

It is **not** an AI lie detector, an agent transcript auditor, a universal security scanner, a complete formal verifier, an AI model evaluator, a replacement for unit or integration tests, or a production observability platform.

A passing check is evidence about that configured scenario against the loaded application — not proof that the entire application is secure, and not proof about a deployed production environment.

### Real-path verification

Real-path verification tests a claimed invariant through the application's actual entrypoint while collecting runtime evidence about the implementation path that handled the request.

### Execution-path gap

An execution-path gap occurs when a required implementation exists and may function correctly in isolation, but the runtime path responsible for the claimed behavior does not execute it.

---

## Origin

RealPath grew out of forensic debugging of an AI-assisted project where the apparent description of the system sometimes diverged from what actually happened at runtime.

In one case, a security component existed and passed its unit tests but was not present in the application path responsible for enforcing the intended property.

In another, the architecture explicitly separated AI proposals from human judgment, yet implementation introduced a default reviewer value of `"human"`. That allowed machine-produced records to acquire apparent human provenance without requiring a separately authenticated human action.

Both failures led to the same question:

**Can we verify what actually happened rather than trusting code structure, labels, green tests, or an agent's completion report?**

RealPath exists to provide runtime evidence for configured application invariants.

---

## The problem

Component verification is not integration verification.

```text
"Auth protects this route"
→ Did the auth component actually execute?

"Human reviewed this"
→ Did the authenticated human-review path actually execute?

"Approval is required"
→ Did the approval gate actually participate in the runtime path?
```

Do not trust the label. Verify the path that produced it.

RealPath does not decide philosophically whether a record is “really human”. The application defines the path. RealPath checks whether that path ran.

---

## How RealPath differs

Adjacent tools may focus on coding-agent transcript claims, workflow/skill compliance, completion gates, agent observability, or AI security scanning.

RealPath stays on this path:

```text
application invariant
        ↓
actual application entrypoint
        ↓
observable behavior
        +
Python runtime path evidence
        ↓
deterministic verdict
```

It does not parse agent transcripts and does not include editor/agent adapters.

---

## Quick start

This repository is not published on PyPI. Install from a clone:

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
realpath doctor
realpath verify --config examples/dead_owner_scope/realpath.vulnerable.yaml
```

Expected: `REALPATH STATUS: FAIL`, exit code `1`.

```bash
realpath verify --config examples/dead_owner_scope/realpath.fixed.yaml
```

Expected: `REALPATH STATUS: PASS`, exit code `0`.

---

## Execution modes

### In-process (default)

Uses Starlette `TestClient` against the loaded ASGI app. Useful, still in-process.

```yaml
execution:
  mode: inprocess
  isolation: per_check
```

`per_check` (default for factories) calls the application factory again for each check so prior checks do not leak state. An `application.app` singleton cannot be reconstructed; state may persist. RealPath does not pretend otherwise.

### Server

Starts a **local instrumented server process**, sends the configured request over localhost HTTP, and collects call evidence from that child process.

```yaml
execution:
  mode: server
```

This is a local server process. It is not the user's deployed production environment.

> Server mode exercises the application over a real localhost HTTP boundary while RealPath instruments the Python server process.

YAML cannot launch arbitrary shell commands.

---

## Examples

The engine is not taught anything special about these demos.

### Execution-path gap

```text
OwnerScope exists:          YES
OwnerScope unit tests:      PASS
OwnerScope runtime calls:   0

REALPATH: FAIL
```

```bash
realpath verify --config examples/dead_owner_scope/realpath.vulnerable.yaml
```

Fixed:

```bash
realpath verify --config examples/dead_owner_scope/realpath.fixed.yaml
```

Details: [examples/dead_owner_scope/README.md](examples/dead_owner_scope/README.md).

### False human provenance

```text
Stored reviewer:            "human"
Authenticated human path:   0 calls
Default-human fallback:     1 call

REALPATH: FAIL
```

A coding agent introduced a fallback that labeled missing reviewer identity as `"human"`. That implementation could assign apparent human provenance without requiring a separately authenticated human action.

```bash
realpath verify --config examples/false_human_provenance/realpath.vulnerable.yaml
realpath verify --config examples/false_human_provenance/realpath.fixed.yaml
```

Details: [examples/false_human_provenance/README.md](examples/false_human_provenance/README.md).

```text
Do not trust the label.
Verify the path that produced it.
```

---

## Writing `realpath.yaml`

```yaml
version: 1

application:
  factory: myapp.main:create_app
  # or: app: myapp.main:app

execution:
  mode: inprocess   # or server
  isolation: per_check

checks:
  - name: cross-user-isolation
    request:
      method: GET
      path: /resources/item
      headers:
        X-User: example
    expect:
      status: 403
    runtime:
      required_calls:
        - myapp.owner_scope:OwnerScope.enforce
      forbidden_calls:
        - myapp.repository:Repository.get_all_unscoped
      ordered_calls:
        - myapp.owner_scope:OwnerScope.enforce
        - myapp.repository:Repository.get_by_id
```

`ordered_calls` means: at least one invocation of each step occurs after the previous step. They need not be adjacent.

Runtime targets must resolve to real Python callables **before** a scenario runs. A typo is `ERROR` (exit 2), not a zero-count `FAIL`.

Naming: `module.path:function` or `module.path:Class.method`.

Configuration is trusted project configuration. RealPath imports and executes that code. It is not a sandbox.

### CLI

```text
realpath verify
realpath verify --config path/to/realpath.yaml
realpath verify --verbose
realpath verify --json
realpath verify --evidence-out evidence.json
realpath doctor
realpath --version
```

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Every configured invariant **PASS** |
| 1 | One or more invariants **FAIL** (scenario ran; property did not hold) |
| 2 | **ERROR** — RealPath could not reliably evaluate (bad config, missing target, tracer calibration, app/server failure) |

`FAIL` and `ERROR` are not the same. A broken tracer is `ERROR`, not “required call count 0”.

### Evidence

`--evidence-out` writes a JSON bundle: RealPath version, UTC timestamp, config SHA-256, source fingerprint, git commit if available, per-check assertions, invocation counts, ordered-call evidence, verdict.

Request/response bodies are not copied. Common secret-bearing headers are recorded by name only, not value.

The source fingerprint hashes `.py`, `.yaml`, `.yml`, `.toml`, `.md`, and `.cff` files under the working directory, excluding `.git`, virtualenvs, caches, `build/`, `dist/`, and the evidence file itself.

---

## `realpath doctor`

Runs live self-tests (package import, config parser, in-process tracer, threaded tracer, target resolution, TestClient tracing, local server tracing).

`UNAVAILABLE` means an optional capability is not installed. `FAIL` means a required capability did not work.

Exit 0 = healthy. Exit 2 = RealPath cannot reliably operate.

---

## What RealPath does NOT prove

- that the entire application is secure
- that unconfigured routes are safe
- that every possible execution path was exercised
- that a deployed production system matches this local run
- that unit-tested components are correct in every case
- anything about agent transcripts, browsers, or other languages

---

## Why this matters for coding agents

Agents often treat “file exists”, “imports work”, and “tests passed” as completion. Those signals do not establish that the feature is active on the runtime path that handles real requests.

This is **false completion** / **unsupported completion**, not a claim that agents intentionally lie.

---

## Roadmap

Not in this version: other languages, browser automation, remote production instrumentation, OpenTelemetry, LLM judges, transcript parsers, SaaS, or auto-generated invariants.

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security notes: [SECURITY.md](SECURITY.md).

```bash
pip install -e ".[dev]"
pytest
realpath doctor
```

Keep the engine generic. Demo names belong in `examples/` and tests that load those examples.

---

## License

MIT. See [LICENSE](LICENSE).
