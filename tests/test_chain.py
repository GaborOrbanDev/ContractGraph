"""
The upload chain, without the agent and without a database.

data/corpus/CHAIN.md claims a specific end state after the five documents are
loaded in order. This file makes that claim testable: the extractions below are
what a correct agent would produce for each document's parties, and the store is
an in-memory graph that accumulates exactly as GraphDB would.

Running the real chain costs an LLM call per document and a container. This costs
nothing, and it fails in the same place.
"""

from rdflib import Graph, URIRef
from rdflib.namespace import OWL

from conftest import ONTOLOGY, PREAMBLE, RULES
from contract_graph.domain.resolve import resolve

DATA = "https://example.org/contractgraph/data/"

NORTHWIND_ADDRESS = "Speicherstadt 14, 20457 Hamburg, Germany"
BRIGHTPATH_ADDRESS = "12 Harcourt Street, Dublin 2, Ireland"

# What a correct extraction says about the parties of each document. Trimmed to
# the entities and the contract, because identity is what the chain is about.
EXTRACTIONS = {
"01": f"""
ex:contract a cg:FrameworkAgreement ;
    cg:contractNumber "NW-MSA-2026-0148" ;
    cg:contractTitle "Master Services Agreement" ;
    cg:hasParty ex:role_customer, ex:role_supplier .
ex:role_customer a cg:PartyRole ; cg:roleLabel "Customer" ; cg:isPlayedBy ex:party_nw .
ex:role_supplier a cg:PartyRole ; cg:roleLabel "Supplier" ; cg:isPlayedBy ex:party_bp .
ex:party_nw a cg:LegalEntity ; cg:legalName "Northwind Logistics Group GmbH" ;
    cg:registeredAddress "{NORTHWIND_ADDRESS}" ;
    cg:registrationNumber "HRB 214887" ; cg:taxIdentifier "DE812993457" .
ex:party_bp a cg:LegalEntity ; cg:legalName "Brightpath Analytics Ltd." ;
    cg:registeredAddress "{BRIGHTPATH_ADDRESS}" ; cg:registrationNumber "IE 645912" .
ex:contract cg:hasSignature ex:sig_vogel .
ex:sig_vogel a cg:Signature ; cg:signedBy ex:person_vogel ;
    cg:signsOnBehalfOf ex:role_customer ; cg:signedOnDate "2026-01-15"^^xsd:date .
ex:person_vogel a cg:NaturalPerson ; cg:legalName "Katrin Vogel" .
""",

# No registration number anywhere: both companies must be linked, not minted.
"02": f"""
ex:contract a cg:CallOff ;
    cg:contractNumber "NW-CO-2026-0148-03" ;
    cg:callsOff ex:framework ;
    cg:hasParty ex:role_customer, ex:role_supplier .
ex:framework a cg:FrameworkAgreement ; cg:contractNumber "NW-MSA-2026-0148" .
ex:role_customer a cg:PartyRole ; cg:roleLabel "Customer" ; cg:isPlayedBy ex:party_nw .
ex:role_supplier a cg:PartyRole ; cg:roleLabel "Supplier" ; cg:isPlayedBy ex:party_bp .
ex:party_nw a cg:LegalEntity ; cg:legalName "Northwind Logistics Group GmbH" ;
    cg:registeredAddress "{NORTHWIND_ADDRESS}" .
ex:party_bp a cg:LegalEntity ; cg:legalName "Brightpath Analytics Ltd." ;
    cg:registeredAddress "{BRIGHTPATH_ADDRESS}" .
""",

# Registration numbers restated: identity settled by minting, no links wanted.
"03": f"""
ex:contract a cg:Amendment ;
    cg:contractNumber "NW-MSA-2026-0148-A02" ;
    cg:amends ex:principal ;
    cg:hasParty ex:role_customer, ex:role_supplier .
ex:principal a cg:FrameworkAgreement ; cg:contractNumber "NW-MSA-2026-0148" .
ex:role_customer a cg:PartyRole ; cg:roleLabel "Customer" ; cg:isPlayedBy ex:party_nw .
ex:role_supplier a cg:PartyRole ; cg:roleLabel "Supplier" ; cg:isPlayedBy ex:party_bp .
ex:party_nw a cg:LegalEntity ; cg:legalName "Northwind Logistics Group GmbH" ;
    cg:registeredAddress "{NORTHWIND_ADDRESS}" ; cg:registrationNumber "HRB 214887" .
ex:party_bp a cg:LegalEntity ; cg:legalName "Brightpath Analytics Ltd." ;
    cg:registeredAddress "{BRIGHTPATH_ADDRESS}" ; cg:registrationNumber "IE 645912" .
ex:contract cg:hasSignature ex:sig_vogel .
ex:sig_vogel a cg:Signature ; cg:signedBy ex:person_vogel ;
    cg:signsOnBehalfOf ex:role_customer ; cg:signedOnDate "2026-06-26"^^xsd:date .
ex:person_vogel a cg:NaturalPerson ; cg:legalName "Katrin Vogel" .
""",

# Brightpath by name alone; a new company; and the look-alike.
"04": """
ex:contract a cg:StandaloneContract ;
    cg:contractNumber "BPA-NDA-2026-011" ;
    cg:hasParty ex:role_discloser, ex:role_recipient, ex:role_permitted .
ex:role_discloser a cg:PartyRole ; cg:roleLabel "Discloser" ; cg:isPlayedBy ex:party_bp .
ex:role_recipient a cg:PartyRole ; cg:roleLabel "Recipient" ; cg:isPlayedBy ex:party_cv .
ex:role_permitted a cg:PartyRole ; cg:roleLabel "Second Recipient" ;
    cg:isPlayedBy ex:party_nws .
ex:party_bp a cg:LegalEntity ; cg:legalName "Brightpath Analytics Ltd." .
ex:party_cv a cg:LegalEntity ; cg:legalName "Corvus Freight Solutions B.V." ;
    cg:registeredAddress "Weena 690, 3012 CN Rotterdam, the Netherlands" ;
    cg:registrationNumber "78412903" .
ex:party_nws a cg:LegalEntity ; cg:legalName "Northwind Logistics Solutions Ltd." ;
    cg:registeredAddress "8 Deansgate, Manchester M3 2FW, United Kingdom" .
""",

# By now each company is in the store under two URIs joined by sameAs.
"05": f"""
ex:contract a cg:FulfilmentRecord ;
    cg:contractNumber "NW-AC-2026-0148-03-01" ;
    cg:fulfils ex:calloff ;
    cg:hasParty ex:role_customer, ex:role_supplier .
ex:calloff a cg:CallOff ; cg:contractNumber "NW-CO-2026-0148-03" .
ex:role_customer a cg:PartyRole ; cg:roleLabel "Northwind" ; cg:isPlayedBy ex:party_nw .
ex:role_supplier a cg:PartyRole ; cg:roleLabel "Brightpath" ; cg:isPlayedBy ex:party_bp .
ex:party_nw a cg:LegalEntity ; cg:legalName "Northwind Logistics Group GmbH" ;
    cg:registeredAddress "{NORTHWIND_ADDRESS}" .
ex:party_bp a cg:LegalEntity ; cg:legalName "Brightpath Analytics Ltd." ;
    cg:registeredAddress "{BRIGHTPATH_ADDRESS}" .
""",
}

NORTHWIND_HUB = URIRef(f"{DATA}agent/reg/hrb_214887")
BRIGHTPATH_HUB = URIRef(f"{DATA}agent/reg/ie_645912")


def run_chain():
    """Load the five documents in order into one accumulating store."""
    store, reports = Graph(), {}
    for number in sorted(EXTRACTIONS):
        graph, report = resolve(PREAMBLE + EXTRACTIONS[number], RULES, RULES,
                                ONTOLOGY, store)
        store += graph
        reports[number] = report
    return store, reports


def names(store: Graph, uri) -> set[str]:
    return {str(o) for o in store.objects(uri, URIRef("http://example.org/contractgraph#legalName"))}


# --------------------------------------------------------------------------- #

def test_document_one_mints_both_companies_globally_and_links_nothing():
    _, reports = run_chain()
    assert reports["01"].links == []
    minted = {uri for _, uri, why in reports["01"].minted if why.startswith("global")}
    assert str(NORTHWIND_HUB) in minted and str(BRIGHTPATH_HUB) in minted


def test_document_two_links_both_companies_to_document_one():
    """The headline case: name and address only, and it must still find them."""
    _, reports = run_chain()
    assert len(reports["02"].links) == 2
    assert {target for _, target, _ in reports["02"].links} == {
        str(NORTHWIND_HUB), str(BRIGHTPATH_HUB)}
    assert {key for _, _, key in reports["02"].links} == {"name_addr"}


def test_document_three_needs_no_links_because_it_states_the_identifiers():
    _, reports = run_chain()
    assert reports["03"].links == []
    minted = {uri for _, uri, _ in reports["03"].minted}
    assert str(NORTHWIND_HUB) in minted and str(BRIGHTPATH_HUB) in minted


def test_document_four_links_on_name_alone_and_leaves_the_lookalike_apart():
    store, reports = run_chain()
    assert [key for _, _, key in reports["04"].links] == ["name"]
    assert reports["04"].links[0][1] == str(BRIGHTPATH_HUB)
    lookalike = URIRef(f"{DATA}contract/ref/bpa_nda_2026_011/agent/"
                       "northwind_logistics_solutions_ltd")
    assert lookalike in set(store.subjects())
    assert list(store.objects(lookalike, OWL.sameAs)) == []


def test_document_five_still_links_once_the_identity_wears_two_uris():
    """This is what the sameAs-cluster collapse exists for. Without it document 5
    sees two candidates per company and refuses to link at all."""
    _, reports = run_chain()
    assert reports["05"].ambiguous == []
    assert len(reports["05"].links) == 2
    assert {target for _, target, _ in reports["05"].links} == {
        str(NORTHWIND_HUB), str(BRIGHTPATH_HUB)}


def test_links_form_a_star_around_the_identifier_derived_node():
    """Every link points at the global URI, not at whichever document arrived
    first, so the identity graph stays one hop deep."""
    store, _ = run_chain()
    for _, target in store.subject_objects(OWL.sameAs):
        assert target in (NORTHWIND_HUB, BRIGHTPATH_HUB), target


def test_cross_document_references_resolve_without_any_linking():
    """callsOff, amends and fulfils reach their targets purely by minting: both
    documents state the same contract number, so both mint the same URI."""
    store, _ = run_chain()
    cg = "http://example.org/contractgraph#"
    msa = URIRef(f"{DATA}contract/ref/nw_msa_2026_0148")
    calloff = URIRef(f"{DATA}contract/ref/nw_co_2026_0148_03")
    assert (calloff, URIRef(cg + "callsOff"), msa) in store
    assert (URIRef(f"{DATA}contract/ref/nw_msa_2026_0148_a02"), URIRef(cg + "amends"), msa) in store
    assert (URIRef(f"{DATA}contract/ref/nw_ac_2026_0148_03_01"),
            URIRef(cg + "fulfils"), calloff) in store


def test_the_store_ends_with_four_distinct_companies():
    """Counted over companies only: people carry a legalName too, and are
    deliberately not merged across documents."""
    store, _ = run_chain()
    cg = "http://example.org/contractgraph#"
    companies = set(store.subjects(URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"),
                                   URIRef(cg + "LegalEntity")))
    names = {str(n) for c in companies for n in store.objects(c, URIRef(cg + "legalName"))}
    assert len(names) == 4, sorted(names)


def test_no_blank_node_and_no_agent_slug_reaches_the_store():
    store, _ = run_chain()
    from rdflib import BNode
    everything = set(store.subjects()) | set(store.objects())
    assert not [n for n in everything if isinstance(n, BNode)]
    assert not [n for n in everything if "extraction#" in str(n)]


def test_roles_stay_document_local():
    """'Customer' appears in three documents and must be three different nodes."""
    store, _ = run_chain()
    roles = {str(s) for s in store.subjects(
        URIRef("http://example.org/contractgraph#roleLabel"), None)}
    customers = {r for r in roles if r.endswith("/partyrole/customer")}
    assert len(customers) == 3, customers
    for role in customers:
        assert list(store.objects(URIRef(role), OWL.sameAs)) == []


def test_the_same_person_signing_twice_is_not_merged():
    """Katrin Vogel signs documents 1 and 3. By policy those are two nodes: this
    ontology records little more than a name for a person, and a bare name is not
    evidence of identity — in a real corpus it would put every namesake on one
    node, and with sameAs inference on that is repository-wide.

    schema/identity.yaml is where to change it: cg:NaturalPerson, scope."""
    store, _ = run_chain()
    cg = URIRef("http://example.org/contractgraph#legalName")
    vogel = [s for s in store.subjects(cg, None)
             if str(next(store.objects(s, cg))) == "Katrin Vogel"]
    assert len(vogel) == 2, vogel
    for node in vogel:
        assert list(store.objects(node, OWL.sameAs)) == []


def test_only_companies_are_ever_linked():
    store, _ = run_chain()
    cg = "http://example.org/contractgraph#"
    for subject, _ in store.subject_objects(OWL.sameAs):
        types = set(store.objects(subject, URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")))
        assert URIRef(cg + "LegalEntity") in types, (subject, types)


def test_the_lookalike_is_a_party_so_the_control_actually_runs():
    """A company mentioned only inside a clause has nowhere to go in the ontology,
    and an agent following it would rightly drop the company — leaving this
    control passing vacuously."""
    store, _ = run_chain()
    cg = URIRef("http://example.org/contractgraph#legalName")
    lookalike = [s for s in store.subjects(cg, None)
                 if str(next(store.objects(s, cg))) == "Northwind Logistics Solutions Ltd."]
    assert len(lookalike) == 1
    assert list(store.objects(lookalike[0], OWL.sameAs)) == []
