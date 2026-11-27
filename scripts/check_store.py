"""
Check the store layer against a running GraphDB, without spending an LLM call.

    docker compose up -d
    uv run python scripts/check_store.py

The extractions come from tests/test_chain.py — they are what a correct agent
would produce for each document's parties. So this exercises everything the real
pipeline does except the extraction itself: minting, linking, the CONSTRUCT that
builds the snapshot, the Graph Store Protocol PUT, and GraphDB's own owl:sameAs
inference. Run it after touching resolve.py, graphdb/client.py or identity.yaml.

It CLEARS the repository first, so point it at a development store only.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from conftest import ONTOLOGY, PREAMBLE, RULES  # noqa: E402
from contract_graph.adapters.graphdb import GraphDbStore  # noqa: E402
from contract_graph.config import Settings  # noqa: E402
from contract_graph.domain.resolve import resolve  # noqa: E402
from test_chain import EXTRACTIONS  # noqa: E402

SETTINGS = Settings()
STORE = GraphDbStore(SETTINGS.graphdb, SETTINGS.paths)
DATA = "https://example.org/contractgraph/data/"
PREFIXES = """
PREFIX cg:  <http://example.org/contractgraph#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX onto: <http://www.ontotext.com/explicit>
"""

results: list[bool] = []


def expect(name: str, condition: bool, detail: str = "") -> None:
    results.append(condition)
    print(f"{'PASS' if condition else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))


def size() -> int:
    return STORE.size()


def load_chain(pdfs: dict[str, Path]) -> None:
    for number in sorted(EXTRACTIONS):
        # Re-fetch every time: what document 2 can link to is what document 1
        # just put in the store.
        snapshot = STORE.snapshot()
        graph, report = resolve(PREAMBLE + EXTRACTIONS[number], pdfs[number],
                                RULES, ONTOLOGY, snapshot)
        STORE.put_document(report.document_graph_uri, graph)
        print(f"  doc {number}: snapshot {len(snapshot):3d} triples -> "
              f"{len(report.minted)} minted, {len(report.links)} linked, "
              f"{len(report.ambiguous)} ambiguous")


def main() -> int:
    pdfs = {p.name[:2]: p for p in sorted((ROOT / "data" / "corpus").glob("[0-9][0-9]_*.pdf"))}
    if len(pdfs) != len(EXTRACTIONS):
        print("Run scripts/make_corpus.py first — the PDFs supply the file digests "
              "that separate one document's named graph from another's.")
        return 1

    STORE.clear()
    print("cleared the repository\n")
    load_chain(pdfs)
    print()

    expect("no blank node survives into the store",
           not STORE.ask("ASK { GRAPH ?g { ?s ?p ?o . FILTER(isBlank(?s) || isBlank(?o)) } }"))

    expect("no extraction-namespace URI survives",
           not STORE.ask('ASK { GRAPH ?g { ?s ?p ?o . FILTER('
                   'STRSTARTS(STR(?s),"http://example.org/contractgraph/extraction#") || '
                   'STRSTARTS(STR(?o),"http://example.org/contractgraph/extraction#")) } }'))

    graphs = STORE.select("SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } }")
    expect("one named graph per document", len(graphs) == len(EXTRACTIONS), f"{len(graphs)}")

    # The headline case. Asked against explicit triples, so what is counted is the
    # link itself rather than the reasoner's closure over it.
    doc2 = STORE.select(PREFIXES + f'''
        SELECT ?s FROM onto: WHERE {{ ?s owl:sameAs ?o .
        FILTER(STRSTARTS(STR(?s), "{DATA}contract/ref/nw_co_2026_0148_03/")) }}''')
    expect("document 2 links both parties on name and address", len(doc2) == 2, f"{len(doc2)}")

    doc3 = STORE.select(PREFIXES + f'''
        SELECT ?s FROM onto: WHERE {{ ?s owl:sameAs ?o .
        FILTER(STRSTARTS(STR(?s), "{DATA}contract/ref/nw_msa_2026_0148_a02/")) }}''')
    expect("document 3 needs no links, having stated the identifiers",
           len(doc3) == 0, f"{len(doc3)} unexpected")

    doc5 = STORE.select(PREFIXES + f'''
        SELECT ?s FROM onto: WHERE {{ ?s owl:sameAs ?o .
        FILTER(STRSTARTS(STR(?s), "{DATA}contract/ref/nw_ac_2026_0148_03_01/")) }}''')
    expect("document 5 links despite each identity wearing two URIs",
           len(doc5) == 2, f"{len(doc5)}")

    # The one that matters most: with sameAs inference on, a wrong link does not
    # add an edge, it merges two companies for every query in the repository.
    expect("the look-alike is not merged with Northwind Group",
           not STORE.ask(PREFIXES + '''
           ASK { ?a cg:legalName "Northwind Logistics Solutions Ltd." ; owl:sameAs ?b .
                 ?b cg:legalName "Northwind Logistics Group GmbH" . }'''))

    expect("no role, signature or representation is linked",
           not STORE.ask(PREFIXES + '''
           ASK { ?s owl:sameAs ?o . ?s a ?t .
                 VALUES ?t { cg:PartyRole cg:Signature cg:Representation } }'''))

    # People are document-scoped by policy — see the cg:NaturalPerson block in
    # schema/identity.yaml for why, and for the one line that changes it.
    expect("no natural person is linked",
           not STORE.ask(PREFIXES +
                   "ASK { ?s a cg:NaturalPerson ; owl:sameAs ?o }"))

    names = STORE.select(PREFIXES +
                   "SELECT DISTINCT ?n WHERE { ?s a cg:LegalEntity ; cg:legalName ?n }")
    expect("four distinct companies", len(names) == 4,
           ", ".join(sorted(r["n"] for r in names)))

    # Every link points at the identifier-derived node, so the identity graph
    # stays one hop deep instead of chaining through arrival order.
    strays = STORE.select(PREFIXES + f'''
        SELECT ?o FROM onto: WHERE {{ ?s owl:sameAs ?o .
        FILTER(STRSTARTS(STR(?o), "{DATA}contract/")) }}''')
    expect("links form a star around the identifier-derived node",
           len(strays) == 0, f"{len(strays)} link(s) point at a contract-scoped URI")

    hub = STORE.select(PREFIXES +
                 f'SELECT ?a WHERE {{ <{DATA}agent/reg/hrb_214887> cg:registeredAddress ?a }}')
    expect("GraphDB's sameAs inference is active", len(hub) >= 1,
           "the hub carries the address the linked documents state")

    before = size()
    snapshot = STORE.snapshot()
    graph, report = resolve(PREAMBLE + EXTRACTIONS["02"], pdfs["02"], RULES, ONTOLOGY, snapshot)
    STORE.put_document(report.document_graph_uri, graph)
    expect("re-loading a document leaves the store unchanged",
           before == size(), f"{before} -> {size()} triples")

    print(f"\n{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
