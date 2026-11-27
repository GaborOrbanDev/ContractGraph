"""
Unit tests for the resolution step. No store, no network: resolve() takes the
snapshot as an argument precisely so this file can exist.

Every test here corresponds to a defect the old postprocess/linking pair had, or
to a property the new design promises.
"""

import pytest
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF

from conftest import ONTOLOGY, PREAMBLE, RULES
from contract_graph.domain.resolve import IdentityRules, resolve, slug

CG = "http://example.org/contractgraph#"
DATA = "https://example.org/contractgraph/data/"


def run(body: str, store: Graph | None = None, source=RULES):
    """Resolve a fragment. `source` only feeds the file digest, so any readable
    file will do for tests that do not care which."""
    return resolve(PREAMBLE + body, source, RULES, ONTOLOGY, store)


def minimal(number='"NW-MSA-2026-0148"', extra: str = "") -> str:
    return f"""
    ex:contract a cg:FrameworkAgreement ;
        cg:contractNumber {number} ;
        cg:hasParty ex:role_customer .
    ex:role_customer a cg:PartyRole ; cg:roleLabel "Customer" ;
        cg:isPlayedBy ex:party_a .
    ex:party_a a cg:LegalEntity ; cg:legalName "Northwind Logistics Group GmbH" ;
        cg:registeredAddress "Speicherstadt 14, 20457 Hamburg, Germany" .
    {extra}
    """


def uris(g: Graph) -> set[str]:
    return {str(n) for n in set(g.subjects()) | set(g.objects())
            if isinstance(n, URIRef)}


# --------------------------------------------------------------------------- #
#  slug — the one normaliser
# --------------------------------------------------------------------------- #

def test_slug_does_not_truncate_a_literal_at_a_slash():
    """The old slugify stripped everything before the last '/', meant for URI
    namespaces but applied to literals too: 'MSA-2026/999' became '999'."""
    assert slug("MSA-2026/999") == "msa_2026_999"
    assert slug("Nordisk A/S") == "nordisk_a_s"


def test_slug_keeps_only_the_local_part_of_a_uri():
    assert slug(URIRef("http://example.org/contractgraph/vocab#Payment")) == "payment"


def test_slug_folds_accents():
    assert slug("Bäckerei Öst Ünion") == "backerei_ost_union"


# --------------------------------------------------------------------------- #
#  Minting
# --------------------------------------------------------------------------- #

def test_a_strong_identifier_mints_the_same_uri_in_two_documents():
    """The whole point of a global key: no link needed, the mentions are one node."""
    entity = 'cg:registrationNumber "HRB 214887" .'
    one, _ = run(minimal('"DOC-1"', f"ex:party_a {entity}"))
    two, _ = run(minimal('"DOC-2"', f"ex:party_a {entity}"))
    shared = f"{DATA}agent/reg/hrb_214887"
    assert shared in uris(one) and shared in uris(two)


def test_contract_number_survives_a_slash():
    _, report = run(minimal('"MSA-2026/999"'))
    assert report.root_uri == f"{DATA}contract/ref/msa_2026_999"


def test_no_agent_slug_survives_resolution():
    g, _ = run(minimal())
    assert not [u for u in uris(g) if "extraction#" in u]


def test_no_blank_node_survives_resolution():
    """Consideration and TimePoint arrive as blank nodes and would otherwise get a
    fresh skolem id from GraphDB on every load, losing their content."""
    g, _ = run(minimal(extra="""
        ex:contract cg:hasEffectiveDate
            [ a cg:TimePoint ; cg:timeKind cgv:Absolute ;
              cg:dateValue "2026-01-15"^^xsd:date ] .
    """))
    assert not [n for n in set(g.subjects()) | set(g.objects()) if isinstance(n, BNode)]
    assert any(u.startswith(f"{DATA}contract/ref/nw_msa_2026_0148/timepoint/") for u in uris(g))


def test_a_node_only_ever_in_object_position_is_still_minted():
    """The old resolve_uris iterated g.subjects(), so a referenced-but-silent node
    kept its slug and leaked the ex: namespace into the store."""
    g, _ = run(minimal(extra="ex:contract cg:callsOff ex:other_contract ."))
    assert not [u for u in uris(g) if "extraction#" in u]


def test_identical_value_objects_collapse_and_different_ones_do_not():
    g, _ = run(minimal(extra="""
        ex:contract cg:hasObligation ex:o1, ex:o2, ex:o3 .
        ex:o1 a cg:Obligation ; cg:obligationSummary "one" ; cg:hasConsideration
            [ a cg:Consideration ; cg:considerationKind cgv:Fixed ;
              cg:amountValue "100.00"^^xsd:decimal ; cg:currency "EUR" ] .
        ex:o2 a cg:Obligation ; cg:obligationSummary "two" ; cg:hasConsideration
            [ a cg:Consideration ; cg:considerationKind cgv:Fixed ;
              cg:amountValue "100.00"^^xsd:decimal ; cg:currency "EUR" ] .
        ex:o3 a cg:Obligation ; cg:obligationSummary "three" ; cg:hasConsideration
            [ a cg:Consideration ; cg:considerationKind cgv:Fixed ;
              cg:amountValue "250.00"^^xsd:decimal ; cg:currency "EUR" ] .
    """))
    considerations = {u for u in uris(g) if "/consideration/" in u}
    assert len(considerations) == 2, considerations


def test_resolution_is_idempotent():
    """Same input twice, byte-identical output — otherwise put_document's PUT
    would rewrite the named graph on every run."""
    first, _ = run(minimal())
    second, _ = run(minimal())
    assert sorted(first.serialize(format="nt").splitlines()) == \
           sorted(second.serialize(format="nt").splitlines())


def test_a_contract_without_a_number_falls_back_to_the_file_digest():
    _, report = run("""
        ex:contract a cg:StandaloneContract ; cg:contractTitle "Untitled" ;
            cg:hasParty ex:role_x .
        ex:role_x a cg:PartyRole ; cg:roleLabel "Party" .
    """)
    assert report.root_uri.startswith(f"{DATA}contract/doc-")


def test_an_extraction_without_exactly_one_contract_is_fatal():
    with pytest.raises(ValueError):
        run('ex:party_a a cg:LegalEntity ; cg:legalName "Orphan Ltd." .')


def test_a_node_unreachable_from_the_contract_is_reported_but_still_minted():
    g, report = run(minimal(extra='ex:stray a cg:LegalEntity ; cg:legalName "Stray Ltd." .'))
    assert report.unreachable == ["http://example.org/contractgraph/extraction#stray"]
    assert not [u for u in uris(g) if "extraction#" in u]


def test_vocabulary_and_ontology_terms_are_left_alone():
    g, _ = run(minimal(extra="""
        ex:contract cg:hasObligation ex:o1 .
        ex:o1 a cg:Obligation ; cg:obligationKind cgv:Payment ;
            cg:obligationSummary "pay" ; cg:hasObligor ex:role_customer .
    """))
    assert URIRef("http://example.org/contractgraph/vocab#Payment") in set(g.objects())
    assert URIRef(f"{CG}Obligation") in set(g.objects())


# --------------------------------------------------------------------------- #
#  Linking
# --------------------------------------------------------------------------- #

def store_with(*entities: tuple[str, str, str | None]) -> Graph:
    """A store snapshot: (uri, legalName, registeredAddress or None).

    Typed cg:LegalEntity because that is what store.snapshot_query constructs —
    it re-asserts the rule's own class, not whichever subclass the data used."""
    g = Graph()
    for uri, name, address in entities:
        node = URIRef(uri)
        g.add((node, RDF.type, URIRef(f"{CG}LegalEntity")))
        g.add((node, URIRef(f"{CG}legalName"), Literal(name)))
        if address:
            g.add((node, URIRef(f"{CG}registeredAddress"), Literal(address)))
    return g


NORTHWIND = "Northwind Logistics Group GmbH"
HAMBURG = "Speicherstadt 14, 20457 Hamburg, Germany"


def test_a_single_match_yields_one_sameas():
    store = store_with((f"{DATA}agent/reg/hrb_214887", NORTHWIND, HAMBURG))
    g, report = run(minimal(), store)
    links = list(g.subject_objects(OWL.sameAs))
    assert len(links) == 1
    assert str(links[0][1]) == f"{DATA}agent/reg/hrb_214887"
    assert report.links[0][2] == "name_addr"


def test_two_candidates_yield_no_link_at_all():
    """The old linker added a sameAs to *every* candidate. GraphDB runs with
    sameAs inference on, so that silently merged unrelated companies for every
    query in the repository."""
    store = store_with((f"{DATA}agent/reg/a", NORTHWIND, HAMBURG),
                       (f"{DATA}agent/reg/b", NORTHWIND, HAMBURG))
    g, report = run(minimal(), store)
    assert list(g.subject_objects(OWL.sameAs)) == []
    assert len(report.ambiguous) == 1
    assert report.ambiguous[0][1] == "name_addr"


def test_a_globally_minted_node_is_never_linked():
    """Its identity is already settled; there is nothing to assert."""
    store = store_with((f"{DATA}agent/reg/somewhere_else", NORTHWIND, HAMBURG))
    g, report = run(minimal(extra='ex:party_a cg:registrationNumber "HRB 214887" .'), store)
    assert list(g.subject_objects(OWL.sameAs)) == []
    assert report.links == []


def test_a_similar_name_does_not_link():
    store = store_with((f"{DATA}agent/reg/hrb_214887", NORTHWIND, HAMBURG))
    g, _ = run(minimal(extra="""
        ex:contract cg:hasParty ex:role_other .
        ex:role_other a cg:PartyRole ; cg:roleLabel "Recipient" ;
            cg:isPlayedBy ex:party_lookalike .
        ex:party_lookalike a cg:LegalEntity ;
            cg:legalName "Northwind Logistics Solutions Ltd." ;
            cg:registeredAddress "8 Deansgate, Manchester M3 2FW, United Kingdom" .
    """), store)
    linked = {str(s) for s, _ in g.subject_objects(OWL.sameAs)}
    assert not any("lookalike" in u or "solutions" in u for u in linked)


def test_the_strongest_matching_key_wins_and_stops():
    """A node matched on name+address must not also link on name alone."""
    store = store_with((f"{DATA}agent/reg/hrb_214887", NORTHWIND, HAMBURG))
    g, report = run(minimal(), store)
    assert len(report.links) == 1


def test_a_weaker_key_gets_its_turn_when_the_stronger_one_cannot_apply():
    store = store_with((f"{DATA}agent/reg/hrb_214887", NORTHWIND, HAMBURG))
    g, report = run("""
        ex:contract a cg:StandaloneContract ; cg:contractNumber "NDA-1" ;
            cg:hasParty ex:role_x .
        ex:role_x a cg:PartyRole ; cg:roleLabel "Discloser" ; cg:isPlayedBy ex:party_a .
        ex:party_a a cg:LegalEntity ; cg:legalName "Northwind Logistics Group GmbH" .
    """, store)
    assert len(report.links) == 1
    assert report.links[0][2] == "name"


def test_document_local_classes_are_never_linked():
    """A PartyRole belongs to its contract. Linking one would be a category error."""
    store = Graph()
    role = URIRef(f"{DATA}contract/other/partyrole/customer")
    store.add((role, RDF.type, URIRef(f"{CG}PartyRole")))
    store.add((role, URIRef(f"{CG}roleLabel"), Literal("Customer")))
    g, report = run(minimal(), store)
    assert not [t for t in g.subject_objects(OWL.sameAs) if "partyrole" in str(t[0])]


def test_two_mentions_of_one_company_in_one_document_need_no_linking():
    """They mint to the same URI, so intra-document resolution falls out for free."""
    g, _ = run(minimal(extra="""
        ex:contract cg:hasParty ex:role_second .
        ex:role_second a cg:PartyRole ; cg:roleLabel "Payer" ; cg:isPlayedBy ex:party_dup .
        ex:party_dup a cg:LegalEntity ; cg:legalName "Northwind Logistics Group GmbH" ;
            cg:registeredAddress "Speicherstadt 14, 20457 Hamburg, Germany" .
    """))
    assert len({u for u in uris(g) if "/agent/" in u}) == 1


# --------------------------------------------------------------------------- #
#  Rule file
# --------------------------------------------------------------------------- #

def test_the_shipped_rules_load_and_validate():
    rules = IdentityRules.from_file(RULES, Graph().parse(str(ONTOLOGY), format="turtle"))
    assert rules.ancestors[URIRef(f"{CG}LegalEntity")] >= {URIRef(f"{CG}Agent")}


def test_a_rule_naming_itself_by_an_unmatched_property_is_rejected():
    with pytest.raises(ValueError):
        IdentityRules({
            "base": DATA, "prefixes": {"cg": CG}, "root": "cg:Contract",
            "identity": [{"class": "cg:Contract", "scope": "shared", "keys": [
                {"name": "x", "of": ["cg:contractNumber"],
                 "label": ["cg:contractTitle"], "mint": "global"}]}],
        })


def test_an_unknown_prefix_is_rejected_at_load_time():
    with pytest.raises(KeyError):
        IdentityRules({
            "base": DATA, "prefixes": {"cg": CG}, "root": "cg:Contract",
            "identity": [{"class": "zz:Thing", "scope": "shared", "keys": []}],
        })


def test_an_identity_already_held_under_two_uris_counts_as_one_candidate():
    """After document two links its local Northwind to document one's global one,
    the store holds the company twice. Document five must still link — and to the
    global URI, so the sameAs graph stays a star rather than a chain."""
    store = store_with((f"{DATA}agent/reg/hrb_214887", NORTHWIND, HAMBURG),
                       (f"{DATA}contract/ref/nw_co_2026_0148_03/agent/northwind_logistics_group_gmbh",
                        NORTHWIND, HAMBURG))
    store.add((URIRef(f"{DATA}contract/ref/nw_co_2026_0148_03/agent/northwind_logistics_group_gmbh"),
               OWL.sameAs, URIRef(f"{DATA}agent/reg/hrb_214887")))
    g, report = run(minimal('"NW-AC-2026-0148-03-01"'), store)
    assert report.ambiguous == []
    assert len(report.links) == 1
    assert report.links[0][1] == f"{DATA}agent/reg/hrb_214887"
