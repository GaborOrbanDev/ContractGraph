"""Deterministic URIs and owl:sameAs for an LLM-extracted graph.

See docs/resolution.md for the identity model this implements.
"""

from __future__ import annotations

import hashlib
import logging
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS

log = logging.getLogger(__name__)

# A node in a namespace we did not invent is left alone; everything else is a
# name the agent made up. identity.yaml's prefixes are added to these.
STANDARD_NAMESPACES = (
    str(RDF), str(RDFS), str(OWL),
    "http://www.w3.org/2001/XMLSchema#",
    "http://www.w3.org/2004/02/skos/core#",
)


def slug(value) -> str:
    """Minting and matching share this, so a name that mints a URI cannot then
    fail to link. Only a URI contributes just its local part; a literal never
    does — 'MSA-2026/999' is a contract number, not a path."""
    text = str(value)
    if isinstance(value, URIRef):
        text = text.rsplit("#", 1)[-1].rsplit("/", 1)[-1]
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


def fingerprint(g: Graph, node, rules: IdentityRules, length: int = 8) -> str:
    """A digest of the node's own literals, types and value objects.

    References to other minted nodes are excluded: they still carry the agent's
    slugs, and hashing names we are replacing would make this depend on them.
    """

    def facts(n, seen: set) -> list[str]:
        if n in seen:
            return []
        seen.add(n)
        out = []
        for p, o in g.predicate_objects(n):
            if isinstance(o, Literal) or not rules.is_minted(o):
                out.append(f"{p}|{o}")
            elif isinstance(o, BNode):
                out.extend(f"{p}|{inner}" for inner in facts(o, seen))
        return out

    digest = hashlib.sha256("\x1f".join(sorted(facts(node, set()))).encode())
    return digest.hexdigest()[:length]


class IdentityRules:
    """schema/identity.yaml, plus the ontology's subclass closure."""

    def __init__(self, config: dict, ontology: Graph | None = None):
        self.base: str = config["base"]
        self.prefixes: dict[str, str] = config["prefixes"]
        self.blocks: list[dict] = config["identity"]
        self.root_class: URIRef = self.expand(config["root"])
        self.ancestors = self._closure(ontology)
        self.known_namespaces = STANDARD_NAMESPACES + tuple(self.prefixes.values())
        self._validate()

    @classmethod
    def from_file(cls, path: str | Path, ontology: Graph | None = None) -> IdentityRules:
        return cls(yaml.safe_load(Path(path).read_text()), ontology)

    def expand(self, curie: str) -> URIRef:
        prefix, _, local = curie.partition(":")
        if prefix not in self.prefixes:
            raise KeyError(f"identity.yaml uses prefix '{prefix}:' but never declares it")
        return URIRef(self.prefixes[prefix] + local)

    def _validate(self) -> None:
        """Fail on load rather than halfway through a document."""
        for block in self.blocks:
            self.expand(block["class"])
            if block.get("scope") not in ("shared", "document"):
                raise ValueError(f"{block['class']}: scope must be 'shared' or 'document'")
            for key in block.get("keys", []):
                if not key.get("of"):
                    raise ValueError(f"{block['class']}: key '{key.get('name')}' has no properties")
                if key.get("mint") not in ("global", "local"):
                    raise ValueError(f"{block['class']}: key '{key['name']}' "
                                     f"must mint global or local")
                for step in (s for path in key["of"] + key.get("label", [])
                             for s in path.split("/")):
                    self.expand(step.strip())
                if any(p not in key["of"] for p in key.get("label", [])):
                    raise ValueError(f"{block['class']}: key '{key['name']}' names itself by "
                                     f"a property it does not match on")

    @staticmethod
    def _closure(ontology: Graph | None) -> dict[URIRef, set[URIRef]]:
        """Class to ancestors, so a cg:Agent rule also matches a cg:LegalEntity."""
        if ontology is None:
            return {}
        parents: dict[URIRef, set[URIRef]] = {}
        for sub, sup in ontology.subject_objects(RDFS.subClassOf):
            if isinstance(sub, URIRef) and isinstance(sup, URIRef):
                parents.setdefault(sub, set()).add(sup)
        out: dict[URIRef, set[URIRef]] = {}
        for cls in parents:
            seen, stack = {cls}, list(parents[cls])
            while stack:
                node = stack.pop()
                if node not in seen:
                    seen.add(node)
                    stack.extend(parents.get(node, ()))
            out[cls] = seen
        return out

    def types(self, g: Graph, node) -> set[URIRef]:
        direct = {t for t in g.objects(node, RDF.type) if isinstance(t, URIRef)}
        return direct | {a for t in direct for a in self.ancestors.get(t, set())}

    def specific_type(self, g: Graph, node) -> URIRef | None:
        """The narrowest declared type: the URI segment for nodes no rule covers."""
        direct = sorted((t for t in g.objects(node, RDF.type) if isinstance(t, URIRef)), key=str)
        for candidate in direct:
            if not any(candidate in self.ancestors.get(other, set()) for other in direct):
                return candidate
        return direct[0] if direct else None

    def block_for(self, g: Graph, node) -> dict | None:
        """Direct types before inherited ones, so a subclass block wins."""
        direct = {t for t in g.objects(node, RDF.type) if isinstance(t, URIRef)}
        for match in (direct, self.types(g, node)):
            for block in self.blocks:
                if self.expand(block["class"]) in match:
                    return block
        return None

    def follow(self, g: Graph, node, path: str) -> str | None:
        """Walk a '/'-separated CURIE path. Several values: lowest by string
        order — lossy, but both sides of a comparison choose the same way."""
        current = [node]
        for step in path.split("/"):
            nxt = [o for n in current for o in g.objects(n, self.expand(step.strip()))]
            if not nxt:
                return None
            current = sorted(nxt, key=str)
        return current[0]

    def is_minted(self, node) -> bool:
        """Is this a name the agent invented, and therefore ours to replace?"""
        if isinstance(node, BNode):
            return True
        if not isinstance(node, URIRef):
            return False
        return not any(str(node).startswith(ns) for ns in self.known_namespaces)

    def key(self, g: Graph, node, of: list[str]) -> tuple[str, ...] | None:
        """The comparison key, or None if a part is missing — which is how a
        weaker key gets its turn."""
        values = []
        for path in of:
            value = self.follow(g, node, path)
            if value is None:
                return None
            rendered = slug(value)
            if not rendered:
                return None
            values.append(rendered)
        return tuple(values)


# --------------------------------------------------------------------------- #
#  Report
# --------------------------------------------------------------------------- #

@dataclass
class ResolutionReport:
    """What resolve() did, so it can be checked without re-reading the graph."""
    document_graph_uri: str = ""
    root_uri: str = ""
    minted: list[tuple[str, str, str]] = field(default_factory=list)      # was, now, why
    links: list[tuple[str, str, str]] = field(default_factory=list)       # from, to, key
    ambiguous: list[tuple[str, str, list[str]]] = field(default_factory=list)
    unreachable: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        lines = [f"document graph : {self.document_graph_uri}",
                 f"contract root  : {self.root_uri}",
                 f"minted {len(self.minted)} nodes, linked {len(self.links)}"]
        for was, now, why in self.minted:
            lines.append(f"  {was}  ->  {now}   [{why}]")
        for src, dst, why in self.links:
            lines.append(f"  sameAs  {src}  ->  {dst}   [matched on {why}]")
        for node, why, candidates in self.ambiguous:
            lines.append(f"  AMBIGUOUS  {node} on {why}: {len(candidates)} candidates, "
                         f"no link asserted -> {', '.join(candidates)}")
        for node in self.unreachable:
            lines.append(f"  UNREACHABLE from the contract root: {node}")
        return "\n".join(lines)


# --------------------------------------------------------------------------- #
#  Minting
# --------------------------------------------------------------------------- #

def _reachable(g: Graph, root, rules: IdentityRules) -> list:
    """Breadth-first from the contract root along every edge. Traversing edges
    rather than scanning subjects catches nodes that only appear as objects."""
    order, seen, queue = [], {root}, [root]
    while queue:
        node = queue.pop(0)
        if rules.is_minted(node):
            order.append(node)
        for o in g.objects(node, None):
            if o not in seen and isinstance(o, URIRef | BNode):
                seen.add(o)
                queue.append(o)
    return order


def _mint(g: Graph, node, rules: IdentityRules,
          root_uri: str | None) -> tuple[URIRef | None, str | None]:
    """One node's URI, and where it came from.

    A blank node is not a special case: it is a node with no key, so the last
    branch skolemises it. `root_uri` of None means this node is the contract root,
    which only a global key can name; the caller supplies the fallback.
    """
    block = rules.block_for(g, node)
    if block:
        # Shared uri_segment: a company must land on one URI whether a document
        # typed it cg:LegalEntity or merely cg:Agent.
        cls = slug(block.get("uri_segment") or rules.expand(block["class"]))
        for key in block["keys"]:
            if root_uri is None and key["mint"] != "global":
                continue
            values = rules.key(g, node, key["of"])
            if values is None:
                continue
            tail = "_".join(rules.key(g, node, key.get("label") or key["of"]))
            if key["mint"] == "global":
                return URIRef(f"{rules.base}{cls}/{key['name']}/{tail}"), f"global:{key['name']}"
            return URIRef(f"{root_uri}/{cls}/{tail}"), f"local:{key['name']}"
        if root_uri is None:
            return None, None
    else:
        if root_uri is None:
            return None, None
        specific = rules.specific_type(g, node)
        cls = slug(specific) if specific else "node"
    return URIRef(f"{root_uri}/{cls}/{fingerprint(g, node, rules)}"), "fingerprint"


def _rewrite(g: Graph, mapping: dict) -> Graph:
    """Rebuild rather than mutate: an in-place pass can rewrite a node onto a
    name it is about to rewrite again."""
    out = Graph()
    for prefix, namespace in g.namespaces():
        out.bind(prefix, namespace)
    for s, p, o in g:
        out.add((mapping.get(s, s), p, mapping.get(o, o)))
    return out


# --------------------------------------------------------------------------- #
#  Linking
# --------------------------------------------------------------------------- #

def canonical_map(store: Graph, rules: IdentityRules) -> dict[URIRef, URIRef]:
    """Collapse each owl:sameAs cluster to one representative, preferring the
    global URI. An identity held under several URIs is one candidate, not several
    — without this a chain of documents deadlocks on its own links.
    """
    parent: dict[URIRef, URIRef] = {}

    def find(node: URIRef) -> URIRef:
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    clusters: dict[URIRef, set[URIRef]] = {}
    for a, b in store.subject_objects(OWL.sameAs):
        if isinstance(a, URIRef) and isinstance(b, URIRef):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra
    for node in list(parent):
        clusters.setdefault(find(node), set()).add(node)

    contract_scope = f"{rules.base}contract/"
    out: dict[URIRef, URIRef] = {}
    for members in clusters.values():
        # Global URIs sort before contract-scoped ones; ties break lexically, so
        # the choice never depends on the order documents were loaded in.
        best = min(members, key=lambda u: (str(u).startswith(contract_scope), str(u)))
        out.update(dict.fromkeys(members, best))
    return out


def build_index(store: Graph, rules: IdentityRules) -> dict[tuple, list[URIRef]]:
    """Index the snapshot by the same keys minting uses. Values are cluster
    representatives, so one identity counts once."""
    canonical = canonical_map(store, rules)
    index: dict[tuple, set[URIRef]] = {}
    for node in set(store.subjects(RDF.type, None)):
        if not isinstance(node, URIRef):
            continue
        block = rules.block_for(store, node)
        if not block or block["scope"] != "shared":
            continue
        for key in block["keys"]:
            if key["mint"] != "local":
                continue
            values = rules.key(store, node, key["of"])
            if values:
                index.setdefault((block["class"], key["name"], values), set()).add(
                    canonical.get(node, node))
    return {k: sorted(v, key=str) for k, v in index.items()}


def _link(g: Graph, rules: IdentityRules, minted_locally: dict,
          index: dict, report: ResolutionReport) -> None:
    """Assert owl:sameAs where the store already holds this thing.

    One match links; more than one links nothing and is reported. GraphDB runs
    with sameAs inference on, so a wrong link merges two companies repository-wide.
    """
    for node, block in sorted(minted_locally.items(), key=lambda kv: str(kv[0])):
        for key in block["keys"]:
            if key["mint"] != "local":
                continue
            values = rules.key(g, node, key["of"])
            if values is None:
                continue
            candidates = [c for c in index.get((block["class"], key["name"], values), [])
                          if c != node]
            if not candidates:
                continue
            if len(candidates) > 1:
                report.ambiguous.append(
                    (str(node), key["name"], sorted(str(c) for c in candidates)))
                log.warning("%s matches %d store nodes on %s; no link asserted.",
                            node, len(candidates), key["name"])
                break
            g.add((node, OWL.sameAs, candidates[0]))
            report.links.append((str(node), str(candidates[0]), key["name"]))
            break


# --------------------------------------------------------------------------- #
#  Entry point
# --------------------------------------------------------------------------- #

def file_digest(path: str | Path, length: int = 16) -> str:
    """A document's identity is the bytes of its file."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()[:length]


@lru_cache(maxsize=8)
def load_rules(rules_path: str, ontology_path: str | None) -> IdentityRules:
    ontology = Graph().parse(ontology_path, format="turtle") if ontology_path else None
    return IdentityRules.from_file(rules_path, ontology)


def resolve(extraction: str, source_path: str | Path, rules_path: str | Path,
            ontology_path: str | Path | None = None,
            store: Graph | None = None) -> tuple[Graph, ResolutionReport]:
    """Turn the agent's slug graph into a store-ready one, with a report of every
    decision taken. Raises on invalid Turtle, or on an extraction whose contract
    root cannot be identified."""
    g = Graph()
    g.parse(data=extraction, format="turtle")
    rules = load_rules(str(rules_path), str(ontology_path) if ontology_path else None)
    digest = file_digest(source_path)
    report = ResolutionReport(document_graph_uri=f"{rules.base}graph/{digest}")

    # A document may well mention more than one contract: a call-off names the
    # framework it draws on, an amendment names what it amends. Those are stubs,
    # and a stub is always pointed at. The document's own contract is the one
    # nothing points at.
    contracts = {s for s in set(g.subjects(RDF.type, None))
                 if rules.root_class in rules.types(g, s)}
    roots = sorted(contracts - set(g.objects()), key=str)
    if len(roots) != 1:
        raise ValueError(
            f"expected exactly one unreferenced {rules.root_class} in the extraction, "
            f"found {len(roots)} among {len(contracts)} contract(s): "
            f"{', '.join(str(r) for r in roots) or 'none'}")
    root = roots[0]

    minted_root, root_why = _mint(g, root, rules, None)
    if minted_root is None:
        # The root is the only place file identity enters the URI scheme, and it
        # enters only when the document states no reference of its own.
        minted_root, root_why = URIRef(f"{rules.base}contract/doc-{digest[:10]}"), "file digest"
    root_uri = str(minted_root)
    report.root_uri = root_uri

    nodes = _reachable(g, root, rules)
    stray = sorted((n for n in set(g.subjects()) | set(g.objects())
                    if rules.is_minted(n) and n not in nodes), key=str)
    for node in stray:
        report.unreachable.append(str(node))
        log.warning("%s is not reachable from the contract; minting it anyway.", node)

    mapping: dict = {root: minted_root}
    minted_locally: dict = {}
    report.minted.append((str(root), root_uri, root_why))
    for node in nodes[1:] + stray:
        uri, why = _mint(g, node, rules, root_uri)
        mapping[node] = uri
        report.minted.append((str(node), str(uri), why))
        block = rules.block_for(g, node)
        if why.startswith("local") and block and block["scope"] == "shared":
            minted_locally[uri] = block

    resolved = _rewrite(g, mapping)

    if store is not None and len(store) > 0:
        _link(resolved, rules, minted_locally, build_index(store, rules), report)

    return resolved, report
