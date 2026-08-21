# Security

RealPath executes **trusted local application code** named in `realpath.yaml`. Configuration is trusted project configuration, not an untrusted-input format.

RealPath is **not a sandbox**. Do not run it against untrusted repositories except inside isolation you already trust (VM, container, dedicated user).

It is **not** a proof of total application security. A PASS means the configured scenario produced the expected behavior and the configured Python callables were (or were not) observed on that runtime path.

## Evidence files

`--evidence-out` redacts values for headers whose names look secret-bearing (`Authorization`, `Cookie`, tokens, API keys, and similar). Request and response bodies are not stored in the bundle by default.

Treat evidence files as potentially sensitive anyway: paths, status codes, and function names can still leak internals.

## Reporting vulnerabilities in RealPath

If this repository is hosted on GitHub, use [privately reporting a vulnerability](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability).

Do not file a public issue for an exploitable RealPath defect until it has been addressed or you have been asked to do so.
