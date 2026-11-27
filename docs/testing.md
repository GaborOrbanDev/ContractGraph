# Testing

```bash
uv run pytest tests/ -q                 # 73 tests, no database, no model
uv run python scripts/check_store.py    # 13 checks against a running GraphDB
```

## The suites

`tests/test_resolve.py` — minting and linking, one property per test. Most of them
correspond to a defect the earlier implementation had: a literal truncated at a
slash, a node that only ever appears in object position keeping its slug, a name
matching several store nodes and producing a link to each.

`tests/test_chain.py` — the five-document upload chain, simulated. The extractions
are what a correct agent would produce for each document's parties, and the store
is an in-memory graph that accumulates as GraphDB would. Running the real chain
costs a model call per document and a container; this costs nothing and fails in
the same place.

`tests/test_application.py` — the use cases against fake ports, plus configuration
and wiring. Order matters here: `IngestDocument` must snapshot before extracting
and write only after, a failed extraction must leave the store untouched, and the
job registry must never run two extractions at once. It also pins the settings
precedence — the environment has to beat `config.yaml`, or compose cannot reach
the other containers.

`tests/test_api.py` — the HTTP layer, with the container's store and extractor
overridden. Upload, poll, and the read endpoints.

Lint with `uv run ruff check .`, and check the dependency rule with
`uv run lint-imports`. The contracts are in `pyproject.toml`; what they enforce is
described in `docs/architecture.md`.

`scripts/check_store.py` — the same chain against a real GraphDB, so the SPARQL,
the Graph Store Protocol PUT and GraphDB's `owl:sameAs` inference are all
exercised. It **clears the repository** first, so point it at a development store.

## The corpus

```bash
uv run python scripts/make_corpus.py
```

Five contracts in `data/corpus/`, written as contracts rather than as
questionnaires — nothing is set out in a label/value table, because an extraction
agent that only works on documents laid out for its convenience has not been
tested. `data/corpus/CHAIN.md` says what each document is for.

Each PDF has a `.gt.yaml` beside it: the ground truth, written in slugs rather
than URIs so a judge has to see past the difference in notation. The prose and the
ground truth are two hand-written artefacts and can drift apart, so
`make_corpus.py` checks that every literal the ground truth claims appears
verbatim in the rendered page, and fails the build if it does not.

`data/corpus/JUDGE.md` is the rubric for scoring an extraction against the ground
truth with a model.

## A caution about negative controls

The corpus contains a look-alike company — Northwind Logistics **Solutions** Ltd.
against Northwind Logistics **Group** GmbH — that must never be merged.

It was originally written as a permitted recipient named inside a clause. The
ontology models parties, and a company mentioned only in the body of a clause has
nowhere to go in it, so the agent correctly dropped it — and the check passed
without testing anything. The agreement is now tri-partite and the look-alike is a
real party. A negative control that the extraction never produces is not a control.
