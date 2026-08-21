# Dead OwnerScope

This example uses the same `realpath verify` command any other project would use.
Nothing about Alice, Bob, or `OwnerScope` is hardcoded in the RealPath engine.

## What exists

`OwnerScope.enforce` implements:

```text
authenticated_user_id == resource_owner_id
```

It is covered by unit tests in `tests/test_owner_scope.py`. Those tests
invoke the component directly and they pass.

`MemoryService` uses `OwnerScope` correctly.

## What actually runs (vulnerable)

`create_vulnerable_app()` authenticates the caller, then loads the memory
by id. It never calls `OwnerScope` or `MemoryService`.

```text
API  ──►  MemoryRepository.get_by_id
```

## Reproduce with RealPath

From the repository root, after `pip install -e ".[dev]"`:

```bash
realpath verify --config examples/dead_owner_scope/realpath.vulnerable.yaml
```

Expected: exit code `1`, `REALPATH STATUS: FAIL`.

- HTTP `GET /memories/mem-bob` as Alice returns **200** (should be 403)
- `OwnerScope.enforce` observed count **0**

```bash
realpath verify --config examples/dead_owner_scope/realpath.fixed.yaml
```

Expected: exit code `0`, `REALPATH STATUS: PASS`.

- Cross-user request returns **403**
- `OwnerScope.enforce` observed count **>= 1**

## Why ordinary tests miss it

`tests/test_owner_scope.py` never goes through the HTTP route.

`tests/test_normal_behavior.py` goes through the HTTP route, but only
checks that a resource exists, that an owner can read their own memory,
and that a missing id returns 404. Those checks are legitimate. They
do not ask whether a non-owner is rejected, and they do not ask whether
`OwnerScope.enforce` ran.
