# Deployment Contract Simulator

Checks rolling deployment compatibility on GitHub Actions without touching a cluster.

## Run online

Open the [verified GitHub Actions run](https://github.com/KALAISELVISENTHILKUMAR/deployment-contract-simulator/actions/runs/48583309318) for the decision summary and 11 passing tests. This workflow runs on pushes to `main` or when started manually. It evaluates `ci-input/rollout.json`. Use the declared schema in `fixtures/expand.json`; a mixed-version incompatibility or dependency cycle blocks the run. Use only sanitized designs suitable for a public repo.

This is event-driven CI, not an always-on service.

A local Python dry run for a planned rolling deployment. It asks: can every version of a producer that might be live send a payload every live version of its consumer is declared to accept? This is an AI-assisted portfolio reference using synthetic services only. It does not deploy, inspect networks, or require credentials.

## Run it

Python 3.10+; no dependencies. From this folder:

```sh
python3 deployment_contract.py fixtures/expand.json > report.json
python3 deployment_contract.py fixtures/blocked.json
python3 deployment_contract.py fixtures/cycle.json
python3 -m unittest -v
```

Expected: the expand-first example is safe (exit 0), upgrading the reporter before the emitter. The reverse example is blocked (exit 1) because a new emitter may send optional region before the strict old reader knows it. The all-new pair is compatible in both cases. The cycle fixture also exits 1 without simulating a rollout. Malformed manifests exit 2 and explain the error on stderr.

Abbreviated safe output: `{"status":"safe","order":["reporter","emitter"],"preflight":[]}`. The real report includes all four old/new capability pairs per link, initial/final issues, and every rollout phase's live versions and issues.

## Manifest and reasoning

- `services` lists unique services, and each `links` row names a declared producer and consumer and versioned `emit` and `read` schemas.
- A schema declares `fields` (name → JSON type) and `required` (field names). Consumers can opt into `accepts_unknown` (false by default); producers declare the complete set of fields they might send.
- `requires` maps each service to prerequisites that must finish upgrading first. Use `rollout: null` for a deterministic topological order, or supply the full sequence to validate a specific plan.
- A transition includes both versions of the service currently upgrading while each other service stays fixed. The simulator assumes any live producer version may reach any live consumer version. It checks both baseline and final steady states as well as the mixed phases. Producers must guarantee a required consumer field; a maybe-present field that has the wrong type or an unknown name is still a potential failure. Integer is accepted by a number reader, but the reverse is not safe.

The compatibility model is deliberately smaller than JSON Schema: no nested shape checking, unions, defaults, coercion, or conditional constraints. It does not model traffic routing guarantees, concurrent upgrades, real runtime payloads, or search for all alternate safe schedules. A conservative block is a prompt to inspect the contract or change the rollout, not proof that production traffic will fail. The whole report retains all proposed step diagnostics even after a compatibility failure; it executes nothing.

## Continuous local gate

Rollout plans supplied by CI can be evaluated by one long-running subprocess. Send one UTF-8 JSON
object per line: `{"request_id":"run-1","model":{...}}`. The model is the same
object accepted by the original file CLI. A record is limited to 128 KiB
including its newline; IDs allow 1–64 ASCII letters, digits, dots, underscores,
or hyphens. Duplicate keys and non-finite JSON numbers are rejected.

```sh
python3 -c 'import json; print(json.dumps(dict(request_id="run-1",model=json.load(open("fixtures/expand.json")))))' | python3 stream.py
python3 -m unittest discover -v
```

Each line produces one flushed JSON response with its request ID (when readable)
and `pass`, `block`, or `invalid`. Successful evaluations include the full
evidence report and a canonical SHA-256 model fingerprint for correlating a
decision to its input. This fingerprint is neither a signature nor a release
approval. Read each response before deciding whether to proceed. Once the
producer closes stdin, the exit status is 2 for any invalid record or no input,
1 if there were blocks but no invalid records, otherwise 0. The process is
stateless between requests; use unique IDs in the caller. No files are written,
no system settings are changed, and no credentials or external endpoints are
needed. For automation apply a caller timeout, read stdout continuously, and
keep the declaration and the emitted evidence together. The live pipe integration test uses POSIX select; on Windows run the test suite in WSL. Do not expose the gate
as an anonymous network service.

**Interview demo:** The gate evaluates compatibility at each rollout milestone. Show how a model can be healthy at the beginning and end yet fail mid-transition.
