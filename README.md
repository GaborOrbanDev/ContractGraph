<div align="center">

# ContractGraph

**An LLM agent that reads contract PDFs and writes an ontology-grounded knowledge graph.**

The agent writes RDF in Turtle, checked by SHACL after every write.
A deterministic resolution step then decides which companies are the same.

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![License](https://img.shields.io/badge/license-Apache_2.0-D22128?logo=apache&logoColor=white)](LICENSE)
[![RDF](https://img.shields.io/badge/RDF_·_OWL_·_SHACL-0B7285)](schema/)
[![GraphDB](https://img.shields.io/badge/GraphDB-11-F0563A)](https://graphdb.ontotext.com/)
[![LangChain](https://img.shields.io/badge/LangChain-agent-1C3C3C?logo=langchain&logoColor=white)](src/contract_graph/adapters/extractor/)
[![Phoenix](https://img.shields.io/badge/traced_with-Phoenix-6C47FF)](https://phoenix.arize.com/)

[The agent](#the-extraction-agent) ·
[Identity](#identity-stays-out-of-the-model) ·
[The schema](#the-schema-is-the-domain) ·
[Quickstart](#quickstart) ·
[The demo shell](#the-demo-shell-around-it) ·
[Docs](#documentation)

</div>

---

> [!NOTE]
> **The extraction agent is the project.** It lives in
> [`src/contract_graph/adapters/extractor/`](src/contract_graph/adapters/extractor/).
> The FastAPI backend, upload page and job registry around it are a deliberately
> thin demo shell: just enough to drop a PDF onto a page and look at the result.

## Why a graph

Contracts state who is bound, to whom, to do what, by when and for how much, and
they state it in prose. One contract on its own is easy enough to read. A pile of
them is not: you cannot easily see which agreements commit you to a delivery next
quarter, or what you have agreed with one partner across five separate documents.

The usual fix is to extract a few fields into tables. That fixes in advance which
questions can be asked, and anything nobody planned for is lost. RDF keeps far
more of the meaning: facts are stored as statements, the vocabulary is part of the
data, and each consumer builds the view it needs with SPARQL at query time. The
value is in the graph that forms *across* documents, because that is where
cross-references and repeated counterparties live.

## The extraction agent

The agent is shaped like a **coding agent**, not like a structured-output call. It
does not return a payload for the caller to parse. Instead it has an artefact, one
Turtle file, and a set of tools for editing it:

| Tool | What it does |
|---|---|
| `read_pdf` | reads a slice of the source as a native PDF attachment, so layout and tables survive |
| `write_extraction` | used once, on the first slice: the prefixes plus that slice's triples |
| `append_extraction` | the default way to write, from the second slice onward |
| `edit_extraction` | small changes, such as clearing a finding or adding a value found later |
| `read_extraction` | recalls names already used, once earlier slices have left the context window |

```mermaid
flowchart LR
    pdf(["📄 Contract PDF"]) --> read

    subgraph p1 ["Phase 1 · slice loop"]
        direction TB
        read["read_pdf<br/>5 pages"] --> write["write / append<br/>Turtle with local slugs"]
        write --> shacl{"SHACL after every write<br/>consistency → completeness"}
        shacl -- "findings in the tool result" --> write
        shacl -- "next slice" --> read
    end

    p1 --> p2["Phase 2 · completeness sweep<br/>a checklist built from what is still missing"]
    p2 --> resolve["Deterministic resolution<br/>URIs + owl:sameAs"]
    resolve --> graphdb[("GraphDB<br/>one named graph per document")]
```

**The extraction is the memory, not the context window.** The agent reads five
pages at a time and writes after every slice. A middleware removes older
`read_pdf` results from the context and keeps only the two most recent, so anything
the agent will need later has to be written to the artefact already. A second
phase then sweeps the document with a checklist of what is still missing, because
in contracts a value often sits far from the clause it belongs to.

**Turtle, because it can be left unfinished.** The format has to make sense when it
is incomplete at every step. JSON does not: it is produced whole, it has a fixed
shape, and a missing field reads as a claim about the world. A Turtle triple that
has not been written yet is simply not asserted. The open world assumption is
therefore what makes an incremental, revisable extraction possible, not only how
the finished graph is read.

**SHACL steers the agent; it is not a final check.** Validation runs after every
write and its report is appended to the tool result, so the agent learns what it
broke at the moment it breaks it. Consistency runs first. Completeness runs only
once consistency is clean, and the two mean different things to the agent:

- **Consistency findings are always the agent's to fix.** A document being silent
  cannot explain a malformed or self-contradictory value, such as a term that ends
  before it begins.
- **Completeness findings are a map of gaps, not a task list.** During the sweep
  they become the checklist. Violations must be resolved or explained; warnings
  deserve a deliberate search, but are dropped if that search comes back empty.

**Grounding comes before completeness.** The agent asserts only what the document
states, and never writes a placeholder ("N/A", `""`, `0`, a sentinel date) to
satisfy a shape. A missing triple is correct; an invented one is a defect.

Every model call, tool call and validation result is traced to
[Phoenix](https://phoenix.arize.com/), so you can inspect each run afterwards.

## Identity stays out of the model

The agent never names anything permanently. It writes local slugs such as
`ex:party_northwind`, and it is told to emit each party exactly as the document
presents it. Deciding who is who is not its job.

When the agent finishes, a post-processing hook calls
[`resolve()`](src/contract_graph/domain/resolve.py). This is a pure function of the
extraction, the identity rules and a snapshot of the store: no model and no
network. It gives every node a stable URI and decides which nodes the store
already holds.

```turtle
# 01 · Master Services Agreement            # 02 · Call-off order
ex:party_northwind a cg:LegalEntity ;       ex:party_northwind a cg:LegalEntity ;
    cg:legalName "Northwind Logistics…" ;       cg:legalName "Northwind Logistics…" ;
    cg:registeredAddress "Speicherstadt…" ;     cg:registeredAddress "Speicherstadt…" .
    cg:registrationNumber "HRB 214887" .
```

| | URI after resolution | because |
|---|---|---|
| 01 | `data:agent/reg/hrb_214887` | a registration number is a global key, so any document stating it gets this URI |
| 02 | `data:contract/ref/nw_co_2026_0148_03/agent/northwind_logistics_group_gmbh` | name and address are weaker evidence, so the URI is scoped to the contract |
| 02 → 01 | `owl:sameAs` | exactly one company in the store matches on name and address |

<p align="center">
  <img src="docs/figures/identity.svg" alt="The four URI shapes, and owl:sameAs links forming a star around the node minted from a registration number" width="720">
</p>

- **One rule file decides identity.** [`schema/identity.yaml`](schema/identity.yaml)
  lists, class by class and strongest first, which properties count as evidence.
  It is data rather than prompt text, so identity policy can be reviewed, diffed
  and versioned, and a model cannot overrule it.
- **One match links; more than one links nothing.** GraphDB reasons over
  `owl:sameAs`, so a wrong link would merge two companies in every query. An
  ambiguous match is reported instead of guessed.
- **Links form a star.** Every `owl:sameAs` points at the URI minted from the
  registration number, not at whichever document happened to arrive first.
- **People stay document-scoped.** A name alone is weak evidence, and merging
  people on it would put every namesake on one node.

Why RDF rather than a property graph? Because here identity has to be an
*assertion*. An `owl:sameAs` edge can be queried, justified and withdrawn, whereas
merging two nodes is a destructive write. The full model is in
[docs/resolution.md](docs/resolution.md).

## The schema is the domain

Everything that says what a contract *is* lives in [`schema/`](schema/), and the
Python code contains no ontology terms at all. The ontology is also handed to the
agent as its specification, so its comments are instructions, not documentation.

| File | Defines |
|---|---|
| [`contract-ontology.ttl`](schema/contract-ontology.ttl) | OWL classes and properties, disjointness, and SKOS controlled vocabularies |
| [`shapes-consistency.ttl`](schema/shapes-consistency.ttl) | datatypes, cardinalities and SHACL-SPARQL contradiction checks |
| [`shapes-completeness.ttl`](schema/shapes-completeness.ttl) | what a document of a given kind would normally state |
| [`identity.yaml`](schema/identity.yaml) | which properties count as evidence that two mentions are the same thing |
| [`queries.yml`](schema/queries.yml) | the SPARQL queries behind the read endpoints |

The folder is **mounted** into the container, not built into the image. Change
any file and restart; no rebuild is needed.

## Quickstart

You need Docker, an OpenAI API key and a free GraphDB licence.

```bash
cp .env.example .env              # put your OPENAI_API_KEY in it
cp ~/Downloads/graphdb.license .  # see the note below
docker compose up -d
```

| Service | URL |
|---|---|
| Upload page and API | http://localhost:8000 |
| GraphDB Workbench | http://localhost:7200 |
| Phoenix (agent traces) | http://localhost:6006 |

Drop a PDF onto the page. An extraction takes a few minutes. When it finishes, the
page shows the minted contract URI, the `owl:sameAs` links that were added, and
anything left unlinked because the evidence was ambiguous.

> [!IMPORTANT]
> **GraphDB 11 will not answer a single query without a licence, Free edition
> included.** Without one it still starts, serves the Workbench and reports a size
> from `/size`, then fails every query with `No license was set`.
> Request the free licence from
> [Ontotext](https://www.ontotext.com/products/graphdb/download/) and save it as
> `graphdb.license` in the repository root. The file is gitignored.

<details>
<summary><b>Licence troubleshooting</b></summary>

<br/>

Compose bind-mounts the file and points GraphDB at it explicitly. Do not apply the
licence through the Workbench UI instead. A licence added there is stored in the
`graphdb_data` volume, so it is lost when the volume is removed, and the store
goes back to refusing every query.

If the file is missing at startup, Docker creates an empty directory in its place,
and GraphDB reports the same "no licence" error. The `graphdb` service then stays
`unhealthy` and the app does not start. This is deliberate: the healthcheck runs a
real query rather than reading `/size`.

</details>

<details>
<summary><b>Running from source</b></summary>

<br/>

```bash
docker compose up -d graphdb phoenix
uv sync
uv run python -m contract_graph
```

Tracing is optional. With `PHOENIX__ENABLED=false` the app starts without a
collector, and everything else works the same.

</details>

### Try it on the corpus

[`data/corpus/`](data/corpus/) holds five fictional contracts that reference one
another. They are written the way lawyers write contracts: the facts sit in
recitals and numbered clauses, never in a label/value table. Load them **in
order**, because each document can only link to what is already in the store.
Each one tests a different rule:

| # | Document | What it tests |
|---|---|---|
| 01 | Master Services Agreement | both companies are minted globally from their registration numbers |
| 02 | Call-off order | linking on name and address alone, with no registration numbers |
| 03 | Amendment No. 2 | the registration numbers are stated, so no `owl:sameAs` is needed |
| 04 | Mutual NDA | a name-only match, plus a look-alike company that must stay separate |
| 05 | Acceptance certificate | the company now has two URIs, and the document must still link to it |

Each PDF comes with a `.gt.yaml` ground truth, written in slugs so that a model
judge can compare it with an extraction. To regenerate the corpus, run
`uv run python scripts/make_corpus.py`.

## The demo shell around it

A small FastAPI app is there to make the agent usable: one upload page and a few
read endpoints. It is single-user and local. Documents are extracted one at a time,
because each one links against a snapshot of the store taken before its run, and
jobs are kept in memory only.

| Endpoint | |
|---|---|
| `POST /documents` | upload a PDF and get a job id back |
| `GET /jobs/{id}` | one extraction's progress, and its report when it is done |
| `GET /documents/{graph_uri}` | one document's graph, as Turtle |
| `GET /entities` | each company, with every URI the store holds it under |

Interactive docs, including the remaining endpoints, are served at
http://localhost:8000/docs.

The code follows a hexagonal (ports and adapters) layout, enforced by
[import-linter](https://import-linter.readthedocs.io/). The agent is an adapter
behind an `Extractor` port, so everything else can be tested without a model.

```
src/contract_graph/
├── domain/          resolve.py (identity), models, query catalogue: rdflib + yaml only
├── application/     use cases, the GraphStore and Extractor ports, job registry
├── adapters/        extractor/ (the agent) · graphdb.py
├── entrypoints/     api/ (FastAPI app, routes, upload page)
└── container.py     composition root
```

```bash
uv run pytest -q        # 73 tests, no database and no model needed
uv run ruff check .
uv run lint-imports     # checks the dependency rule
```

## Limits, and where it could go

- **The corpus is small and synthetic.** It demonstrates the mechanism; it does not
  measure extraction quality on real contracts.
- **Matching uses exact equality on normalised literals.** That favours precision
  over recall, since a wrong link would spread to every query, but it also means
  recall depends on how names are spelled. A knowledge graph embedding or a
  relational GNN could propose candidate pairs that the rules cannot match, while
  the rules still make the final decision.
- **The identity keys are written by hand.** They could be mined from a resolved
  corpus, with a human approving each rule.

## Documentation

| | |
|---|---|
| [Architecture](docs/architecture.md) | the layers, the dependency rule, and why the agent is an adapter |
| [Resolution](docs/resolution.md) | URIs, `owl:sameAs`, and the reasoning behind the identity model |
| [Testing](docs/testing.md) | the test suites, the corpus, and the live store check |

## License

[Apache License 2.0](LICENSE)
