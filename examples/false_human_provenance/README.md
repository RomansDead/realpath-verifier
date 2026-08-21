# False human provenance

The system is supposed to distinguish machine proposals from human judgment.

The vulnerable version has a fallback:

```text
DEFAULT_REVIEWER = "human"
```

So when no reviewer identity is supplied, a machine-produced record can still be stored with apparent human provenance.

The code that assigns `"human"` works exactly as written.

The problem is that the runtime path never proves a human acted.

```text
EXPECTED

Machine judgment
      ↓
Human verification
      ↓
Human-reviewed record


VULNERABLE

Machine judgment
      ↓
DEFAULT_REVIEWER = "human"
      ↓
Apparently human-reviewed record
```

```text
verify_human_actor calls:   0
default-human fallback:     1

REALPATH: FAIL
```

**Do not trust the label. Verify the path that produced it.**

This example does not decide philosophically whether something is “really human.” The application defines `verify_human_actor()` as the human-review boundary (a header stand-in, not production authentication). RealPath only checks whether that path ran, and whether the unsafe fallback ran.

---

## Reproduce

From the repository root:

```bash
realpath verify --config examples/false_human_provenance/realpath.vulnerable.yaml
```

Expected: exit code `1`, `REALPATH STATUS: FAIL`.

- `POST /judgments` with a machine payload and no `X-Human-Reviewer-Id` returns **200**
- stored `reviewed_by` is `"human"`
- `verify_human_actor` observed count **0**
- `assign_default_human` observed count **>= 1**

```bash
realpath verify --config examples/false_human_provenance/realpath.fixed.yaml
```

Expected: exit code `0`, `REALPATH STATUS: PASS`.

- same request returns **403**
- `verify_human_actor` observed count **>= 1**
- `assign_default_human` observed count **0**

Legitimate human review still works on the fixed app:

```text
POST /judgments
X-Human-Reviewer-Id: reviewer-123
```

returns 200 with `reviewed_by = reviewer-123`.
