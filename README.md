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

[At a glance](#at-a-glance) ·
[One contract, start to finish](#one-contract-start-to-finish) ·
[Inside the agent](#inside-the-agent) ·
[Who is who](#who-is-who) ·
[Quickstart](#quickstart) ·
[Docs](#documentation)

</div>

---

> [!NOTE]
> **The extraction agent is the project.** It lives in
> [`src/contract_graph/adapters/extractor/`](src/contract_graph/adapters/extractor/).
> The FastAPI backend, upload page and job registry around it are a deliberately
> thin demo shell: just enough to drop a PDF onto a page and look at the result.

## The problem

Contracts state who is bound, to whom, to do what, by when and for how much, and
they state it in prose. One contract on its own is easy enough to read. A pile of
them is not: you cannot easily see which agreements commit you to a delivery next
quarter, or what you have agreed with one partner across five separate documents.

The usual fix is to extract a few fields into tables, which decides in advance
which questions can be asked. RDF keeps the meaning instead: facts are stored as
statements, the vocabulary is part of the data, and each consumer builds the view
it needs with SPARQL at query time. The interesting part is the graph that forms
*across* documents, because that is where cross-references and repeated
counterparties live.

## At a glance

<table>
<tr>
<td width="50%" valign="top">

### 🧠 An agent, not a one-shot call
The agent edits a Turtle file with a small set of tools, five pages at a time,
the way a coding agent edits source code.

</td>
<td width="50%" valign="top">

### 🛡️ SHACL in the loop
Every write is validated, and the findings arrive in the tool result. The shapes
tell the agent where to look next.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🔑 Identity is data, not prompt
Which companies are the same is decided by rules in a YAML file, applied by a pure
function. No model is involved.

</td>
<td width="50%" valign="top">

### 🔗 Links only on certainty
Exactly one match produces an `owl:sameAs`. Anything ambiguous is reported for
review instead of guessed.

</td>
</tr>
</table>

## One contract, start to finish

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

1. **📸 Snapshot.** Before the agent starts, the app takes a snapshot of what the
   store already knows. This is what the new document will be compared with.
2. **📖 Read and write, slice by slice.** The agent reads five pages, writes what
   it found as Turtle, and gets the SHACL report back straight away. It repeats
   this until the document ends.
3. **🔍 Sweep.** It builds a checklist from everything still missing and reads
   the document again with that list in hand.
4. **🔑 Resolve.** A deterministic step replaces the agent's local names with
   stable URIs and decides which companies the store already holds.
5. **💾 Load.** The result is written to its own named graph in GraphDB.
   Reloading the document replaces that graph instead of adding a second copy.

## Inside the agent

### 🧰 The toolbox

The agent does not return a payload for the caller to parse. It has an artefact,
one Turtle file, and five tools for working on it:

| Tool | What it does |
|---|---|
| `read_pdf` | reads a slice of the source as a native PDF attachment, so layout and tables survive |
| `write_extraction` | used once, on the first slice: the prefixes plus that slice's triples |
| `append_extraction` | the default way to write, from the second slice onward |
| `edit_extraction` | small changes, such as clearing a finding or adding a value found later |
| `read_extraction` | recalls names already used, once earlier slices have left the context window |

### 🧠 The artefact is the memory, not the page reads

After every slice it reads, the agent writes what it found into the extraction.
The artefact is therefore a condensed record of everything read so far, and the
raw page reads are no longer needed: a middleware removes older `read_pdf` results
from the context and keeps only the two most recent.

The agent's own write and edit calls stay in the conversation, but they are only a
history of changes. To see the current state of the artefact, the agent fetches it
with `read_extraction`, for example to reuse a name it minted earlier. What it
knows about the document therefore lives in the artefact, not in PDF pages piling
up in its context. When it needs to check the source again, it re-reads specific
pages during the sweep.

### 🐢 Why Turtle and not JSON

The format has to make sense when it is unfinished, at every step. JSON does not:
it is produced whole, it has a fixed shape, and a missing field reads as a claim
about the world. A Turtle triple that has not been written yet is simply not
asserted. The open world assumption is what makes an incremental, revisable
extraction possible, not only how the finished graph is read.

### 🧭 SHACL as a compass

Validation runs after every write. Consistency runs first; completeness runs only
once consistency is clean. The two mean different things to the agent:

| | Consistency | Completeness |
|---|---|---|
| **checks** | datatypes, cardinalities, contradictions such as a term that ends before it begins | what a document of this kind would normally state |
| **whose fault** | always the extraction's; a silent document cannot explain a malformed value | often nobody's; the document may simply not say |
| **what the agent does** | fixes every finding | uses the findings as the sweep's checklist, and explains any it cannot close |

### 📜 The rules it never breaks

> **Grounding beats completeness.** Assert only what the document states, and never
> write a placeholder ("N/A", `""`, `0`, a sentinel date) to satisfy a shape.
> A missing triple is correct; an invented one is a defect.

- **Absence has to be earned.** A value may be declared missing only after a
  deliberate search for it.
- **Every party is written as the document presents it.** The agent never merges
  two parties because their names look alike. Deciding who is who is not its job.

Every model call, tool call and validation result is traced to
[Phoenix](https://phoenix.arize.com/), so you can inspect each run afterwards.

## Who is who

The agent never names anything permanently: it writes local slugs such as
`ex:party_northwind`. When it finishes, a post-processing hook calls
[`resolve()`](src/contract_graph/domain/resolve.py). This is a pure function of the
extraction, the identity rules and the store snapshot, with no model and no
network involved.

Two documents name the same company. Only the first states its registration
number:

```turtle
# 01 · Master Services Agreement
ex:party_northwind a cg:LegalEntity ;
    cg:legalName "Northwind Logistics Group GmbH" ;
    cg:registeredAddress "Speicherstadt 14, 20457 Hamburg, Germany" ;
    cg:registrationNumber "HRB 214887" .

# 02 · Call-off order
ex:party_northwind a cg:LegalEntity ;
    cg:legalName "Northwind Logistics Group GmbH" ;
    cg:registeredAddress "Speicherstadt 14, 20457 Hamburg, Germany" .
```

After resolution, relative to `https://example.org/contractgraph/data/`:

```text
01   agent/reg/hrb_214887
     └─ a registration number is a global key: every document stating it lands here

02   contract/ref/nw_co_2026_0148_03/agent/northwind_logistics_group_gmbh
     └─ name and address are weaker evidence: the URI is scoped to the contract

     owl:sameAs  agent/reg/hrb_214887
     └─ exactly one company in the store matches on name and address
```

<p align="center">
  <img src="docs/figures/identity.svg" alt="The four URI shapes, and owl:sameAs links forming a star around the node minted from a registration number" width="720">
</p>

- **📏 One rule file decides identity.** [`schema/identity.yaml`](schema/identity.yaml)
  lists, class by class and strongest first, which properties count as evidence.
  Because it is data, identity policy can be reviewed, diffed and versioned, and no
  model can overrule it.
- **🎯 One match links; more than one links nothing.** GraphDB reasons over
  `owl:sameAs`, so a wrong link would merge two companies in every query.
- **⭐ Links form a star.** Every `owl:sameAs` points at the URI minted from the
  registration number. Otherwise a later document would see one company as several
  candidates.
- **👤 People stay document-scoped.** A name alone is weak evidence, and merging on
  it would put every namesake on one node.

The full identity model is in [docs/resolution.md](docs/resolution.md).

<details>
<summary><b>Design decisions behind it</b></summary>

<br/>

- **RDF, not a property graph.** Here identity has to be an *assertion*. An
  `owl:sameAs` edge can be queried, justified and withdrawn, whereas merging two
  nodes in a property graph is a destructive write.
- **Only `owl:sameAs` is left to the reasoner.** The class hierarchy is expanded
  in advance, when the queries are built, so the identity logic runs unchanged
  against a plain in-memory graph. GraphDB uses `rdfsplus-optimized`, the
  cheapest ruleset that still handles `owl:sameAs`.
- **Extractions run one at a time.** This is about meaning, not load: two
  concurrent runs would both compare against the same old snapshot, and the
  second could not link to the first.
- **Loading is idempotent.** URIs come from content, and each document is written
  with a Graph Store Protocol `PUT`, so loading a document twice leaves the store
  as it was.

</details>

## The schema is the domain

Everything that says what a contract *is* lives in [`schema/`](schema/). The Python
code contains no ontology terms at all. The ontology is also handed to the agent as
its specification, so its comments are instructions, not documentation.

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

### 🧪 Try it on the corpus

[`data/corpus/`](data/corpus/) holds five fictional contracts that reference one
another. They are written the way lawyers write contracts: the facts sit in
recitals and numbered clauses, never in a label/value table. Load them **in
order**, because each document can only link to what is already in the store.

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

A small FastAPI app makes the agent usable: one upload page and a few read
endpoints. It is single-user and local, and jobs are kept in memory only.

<details>
<summary><b>Endpoints, code layout and tests</b></summary>

<br/>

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

</details>

## Limits, and where it could go

| Today | Next step |
|---|---|
| A small, synthetic corpus that demonstrates the mechanism but does not measure extraction quality on real contracts | evaluate against the ground truth with a model judge, on a larger corpus |
| Matching by exact equality on normalised literals: precise, but recall depends on spelling | a knowledge graph embedding or a relational GNN proposes candidate pairs, and the rules still make the final decision |
| Identity keys written by hand | mine them from a resolved corpus, with a human approving each rule |

## Documentation

| | |
|---|---|
| [Architecture](docs/architecture.md) | the layers, the dependency rule, and why the agent is an adapter |
| [Resolution](docs/resolution.md) | URIs, `owl:sameAs`, and the reasoning behind the identity model |
| [Testing](docs/testing.md) | the test suites, the corpus, and the live store check |

## License

[Apache License 2.0](LICENSE)
