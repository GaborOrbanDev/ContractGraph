# Architecture

Hexagonal: a core that knows nothing about how it is reached or what it talks to,
adapters on the outside, and a root that assembles the two.

```
domain/          what the system knows about contracts
                 models.py, resolve.py, queries.py

application/     what the system does, and the ports it needs to do it
                 ports.py, jobs.py, use_cases/

adapters/        implementations of the ports: what the system talks to
                 graphdb.py (GraphStore), extractor/ (Extractor: the LangChain agent)

entrypoints/     where control comes in
                 api/ (app.py, routes.py, schemas.py, static/)
```

At the root sit the modules that are about assembly rather than any one layer:
`config.py`, `container.py` (the composition root), `observability.py` (logging
and tracing, set up once by an entrypoint) and `__main__.py`
(`python -m contract_graph`).

`adapters/` and `entrypoints/` are both outside the core, but they face opposite
ways. An adapter is called *by* the application, through a port it implements. An
entrypoint calls *into* the application. Keeping them apart means the HTTP layer
cannot reach the store except through a use case.

## The dependency rule

| package          | may import                                                         |
|------------------|--------------------------------------------------------------------|
| `domain`         | the standard library, rdflib, yaml                                 |
| `application`    | `domain`                                                           |
| `adapters.*`     | `application.ports`, `domain`, `config` — never each other         |
| `entrypoints.*`  | `application`, `domain`, `container`, `config`, `observability`    |
| `container`      | anything                                                           |

An entrypoint gets an adapter only from the container, never by importing it, and
an adapter never sees the container. `uv run lint-imports` checks all of this; the
contracts are in `pyproject.toml`.

## Why the agent is an adapter

The agent implements the `Extractor` port, and it is built with LangChain, reads
PDFs with pypdf and validates with pyshacl. Inside `application` it would make the
port pointless — the application implementing its own interface — and the core
would no longer be testable without a model.

What is kept out of the adapter is the identity logic. `domain/resolve.py` mints
the URIs and links against the store; the agent's `post_processing_hook` calls it,
because the port promises a store-ready graph rather than the agent's raw slug
Turtle, and an extraction means nothing until it has been resolved. The prompt,
the slicing and the SHACL feedback loop stay in `adapters/extractor/`: they are
how this particular extractor works, not what a contract is.

`domain/` imports nothing but rdflib and yaml. The 39 resolution and chain tests
run against it with no database and no model.

## The schema is a given, not part of the build

`schema/` holds the ontology, the SHACL shapes, the identity rules and the
queries. None of it is in the image: compose mounts the directory, so any of it
can change and the application picks it up on a restart. The image will not start
without the mount, which is the point — a missing schema is a configuration
error, not a silent fallback.

That is why `schema/queries.yml` exists. The SPARQL the read endpoints run names
`cg:` classes and properties, so it is schema knowledge, and baking it into the
code would have tied the application to one ontology.

The contract between the two is the set of query names — `documents`, `entities`,
`entity_documents`, `document_graph` — and the columns each returns, which are
noted above every query in the file. `domain/queries.py` checks the names exist
when the file loads, so a schema that omits one fails at startup rather than on
the first request. Parameters are written `${name}`; that sequence cannot occur in
SPARQL, and a value containing anything that could end the construct it sits in is
rejected rather than interpolated.

## One use case per endpoint

`application/use_cases/` has one class per thing the API can do — `IngestDocument`,
`ListDocuments`, `GetDocument`, `ListEntities` — each with a single `__call__`.
The read ones take a `QueryCatalogue` and ask it for a query by name.

## The two ports

`application/ports.py` has `GraphStore` and `Extractor`, and nothing else. A port
per collaborator is a maintenance cost; two is enough to let every use case be
tested without a database or a model, which `tests/test_application.py` does.

## Dependency injection

`container.py` holds one `DeclarativeContainer`. Routes take collaborators through
`Depends(Provide[Container.x])`, so a test can swap the store and the extractor for
fakes with `container.graph_store.override(...)` — see `tests/test_api.py`.

The extractor is a `Singleton`: it holds a compiled graph and a model client.
The use cases are `Factory` — cheap, and holding no state.

## Extraction is one document at a time

`application/jobs.py` runs extractions behind a `threading.Lock`. This is not about
load. Linking compares the new document against a snapshot of the store taken
*before* the run, so two concurrent extractions would both see the store as it was,
and the second could not link to the first. Serialising them is what makes a chain
of documents mean anything.

The work runs on FastAPI's `BackgroundTasks`, which puts a synchronous callable on
the threadpool for us. Jobs live in memory: a restart loses them, which is
acceptable because the source PDF is still on disk and URIs are content-derived, so
repeating a run produces the same graph.

If that stops being good enough, `IngestDocument` is a plain callable that knows
nothing about who runs it. Putting it behind a durable workflow engine means
replacing `application/jobs.py` and nothing else.

## When the store cannot answer

`GraphDbStore` raises `StoreUnavailable` (defined in `application/ports.py`,
because it is part of the port's contract) for anything that is not a bad request
— an unreachable GraphDB, or one that refuses to serve. `entrypoints/api/app.py` maps
it to a 503 carrying the reason, so a store problem does not surface as an opaque 500.

The licence case is named explicitly in that message, because GraphDB 11 fails in
a way that is easy to misread: unlicensed, it starts normally, serves the
Workbench, and answers `/size` — and then refuses every query. That is why the
compose healthcheck and `/health` both run an actual query instead of reading
`/size`.

## Configuration

`config.py` holds model definitions and no values at all. Every field is required,
so an incomplete configuration fails when the app boots rather than when the
missing value is first read.

Values come from `config.yaml`, which is in the repository and mounted into the
container rather than copied into it. `.env` and the environment override it — in
that order, so `GRAPHDB__BASE_URL` in compose beats the checked-in default. Nested
keys use a double underscore.

The Dockerfile names every path it copies, one `COPY` at a time. Putting a file in
the image is a deliberate edit rather than the absence of an exclusion.
