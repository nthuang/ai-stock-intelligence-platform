# Serializer advisory investigation — December 10, 2026

The prior `technical_dependency_audit.json` remains unchanged as historical
evidence. Its four orjson advisories are real unresolved upstream findings, not
suppressed warnings. Reviewed current GitHub Advisory Database records and CERT/CC
[VU#691395](https://kb.cert.org/vuls/id/691395), plus current official PyPI metadata.

| Reported issue | Affected functionality / range in advisory prose |
|---|---|
| [CVE-2026-111182](https://github.com/advisories/GHSA-8w9h-qcf8-jg86) | loads key-cache collision, 2.0.10–3.13.0 |
| [CVE-2026-111186](https://github.com/advisories/GHSA-gxwc-9pfr-x84p) | compact serialization buffer reservation, 3.12.0/3.13.0 |
| [CVE-2026-111189](https://github.com/advisories/GHSA-xx49-6mph-j9xm) | released-memoryview decoding, 3.5.0–3.13.0 |
| [CVE-2026-120506](https://github.com/advisories/GHSA-x24x-6cph-g679) | compact nested-array serialization; public records and CERT's split with 120505 differ |

CERT describes five issues, including CVE-2026-120505 and NumPy serialization;
the earlier scanner returned four. Preserve that distinction rather than treating
scanner count as exhaustive. Advisory database entries initially lack structured
package/patched-version fields. No official fixed orjson release was available;
PyPI reported 3.13.0 as latest. No exploit payloads were developed or executed.

## Dependency and reachability review

Installed direct parents were langgraph-checkpoint-postgres 3.2.1 (orjson>=3.11.5),
langgraph-sdk 0.4.14 (>=3.11.5), and LangSmith 0.16.4 (>=3.9.14 on CPython).
The last two are transitive through existing LangGraph/LangChain. Application
modules use stdlib JSON and FastAPI's normal JSON responses, not direct orjson.
That alone does not remove transitive exposure: LangGraph SDK decodes HTTP/SSE/
WebSocket responses and serializes request bodies; LangSmith serializes run
inputs, outputs and metadata, including NumPy-capable paths. Research questions,
provider snippets and model outputs are untrusted data that can flow into graph
state/tool results and serializers. Remote SDK/tracing paths are not normally
enabled here and tracing is explicitly disabled, but that is not a substitute for
removing vulnerable code. No application released-memoryview use was identified;
this does not establish the entire dependency graph is unreachable.
Static inspection of the official old PostgreSQL package wheel found orjson use
in its optional PostgresStore filter serializer/deserializer, not in the reviewed
PostgresSaver DDL. This app uses PostgresSaver, not PostgresStore. Distinguish that
unused bundled path from the SDK/tracing paths above; no active exploitability
claim was established by running a payload.

## Supported remediation

Official current releases switched to the maintained temporary replacement
[meteorjson](https://pypi.org/project/meteorjson/3.13.0/): LangSmith **0.16.12**,
LangGraph SDK **0.4.16**, PostgreSQL saver **3.3.0**. Updated only these three
requirements and regenerated the hash lock using existing versions as preferences.
The lock replaces orjson 3.13.0 with meteorjson 3.13.0; no compatibility-extra
`meteorjson-orjson` shim is installed. LangGraph 1.2.25, LangChain Core 1.8.5,
BGE, ONNX Runtime and tokenizer pins stay unchanged. No blind downgrade,
monkeypatch, local serializer fork or advisory suppression.

Actual Python 3.13 installation removed orjson. Re-audit of bootstrap/base/optional
ONNX locks returned zero known vulnerabilities. This is a point-in-time scanner
result, not a universal security guarantee or a claim that upstream orjson is fixed.
The replacement is temporary upstream maintenance: monitor its support lifetime
and subsequent parent-package releases before deployment.

Saver schema review compared the official 3.2.1 wheel's ten internal MIGRATIONS
strings with installed 3.3.0: **exact equality**. Frozen checkpoint revision 1
was not edited. Explicit `v002_serializer` accepts only the known prior ledger,
runs upstream setup, records revision 2 and verifies the reviewed package. Existing
databases need the explicit setup command on an approved database; startup/recovery
never silently stamps an old ledger. All execution/retention guards remain.
Recovery/regression results are recorded in the current development handoff.

No public deployment was performed. Human RAG review, approved live-provider
verification, Docker runtime and hosted CI acceptance remain separate requirements.
