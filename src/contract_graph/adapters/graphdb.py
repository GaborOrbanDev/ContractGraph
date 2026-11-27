"""GraphDB over HTTP. The only module that knows a triple store exists."""

from pathlib import Path

import requests
import yaml
from rdflib import Graph
from rdflib.namespace import RDFS

from contract_graph.application.ports import StoreUnavailable
from contract_graph.config import GraphDbSettings, SchemaPaths

JSON_RESULTS = "application/sparql-results+json"


def _curie_map(prefixes: dict[str, str]) -> dict[str, str]:
    return {namespace: prefix for prefix, namespace in prefixes.items()}


def _subclass_closure(ontology_path: Path, prefixes: dict[str, str]) -> dict[str, set[str]]:
    ontology = Graph().parse(str(ontology_path), format="turtle")
    shorten = _curie_map(prefixes)

    def curie(uri: str) -> str | None:
        for namespace, prefix in shorten.items():
            if uri.startswith(namespace):
                return f"{prefix}:{uri[len(namespace):]}"
        return None

    children: dict[str, set[str]] = {}
    for sub, sup in ontology.subject_objects(RDFS.subClassOf):
        low, high = curie(str(sub)), curie(str(sup))
        if low and high:
            children.setdefault(high, set()).add(low)

    closure: dict[str, set[str]] = {}
    for cls in children:
        seen, stack = {cls}, list(children[cls])
        while stack:
            node = stack.pop()
            if node not in seen:
                seen.add(node)
                stack.extend(children.get(node, ()))
        closure[cls] = seen
    return closure


def snapshot_query(rules_path: Path, ontology_path: Path) -> str:
    """A CONSTRUCT returning exactly the facts linking compares on.

    Built from the same identity.yaml that drives minting, so the two cannot
    drift apart. Subclasses are expanded here rather than left to the reasoner.
    """
    config = yaml.safe_load(Path(rules_path).read_text())
    subclasses = _subclass_closure(ontology_path, config["prefixes"])

    patterns = []
    for block in config.get("identity", []):
        if block.get("scope") != "shared":
            continue
        properties = sorted({step.split("/")[0].strip()
                             for key in block["keys"] if key["mint"] == "local"
                             for step in key["of"]})
        if not properties:
            continue
        index = len(patterns)
        names = [f"?b{index}v{i}" for i in range(len(properties))]
        subject, kinds = f"?b{index}s", f"?b{index}t"
        members = " ".join(sorted(subclasses.get(block["class"], {block["class"]})))
        patterns.append((
            f"{subject} a {block['class']} ; "
            + " ; ".join(f"{p} {v}" for p, v in zip(properties, names, strict=True)) + " .",
            f"{{ VALUES {kinds} {{ {members} }} {subject} a {kinds} . "
            + " ".join(f"OPTIONAL {{ {subject} {p} {v} }}"
                       for p, v in zip(properties, names, strict=True)) + " }",
        ))

    # Plus the links themselves: without them the caller cannot tell an identity
    # already held under two URIs from two genuinely different candidates.
    patterns.append(("?sa owl:sameAs ?sb .", "{ ?sa owl:sameAs ?sb }"))

    if len(patterns) == 1:
        raise ValueError(f"{rules_path} declares no shared class with a local key")

    header = "\n".join(f"PREFIX {p}: <{u}>" for p, u in config["prefixes"].items())
    return (f"{header}\n\nCONSTRUCT {{\n  "
            + "\n  ".join(c for c, _ in patterns)
            + "\n}\nWHERE {\n  " + "\n  UNION\n  ".join(w for _, w in patterns) + "\n}")


def _explain(response: requests.Response) -> str:
    detail = " ".join(response.text.split())[:300]
    if "license" in detail.lower():
        return (f"GraphDB has no valid licence, so it will not evaluate queries or "
                f"accept data. It said: {detail!r}. GraphDB 11 needs a licence file "
                f"even for the Free edition — see the README.")
    return f"GraphDB returned {response.status_code}: {detail!r}"


class GraphDbStore:
    def __init__(self, settings: GraphDbSettings, paths: SchemaPaths,
                 auth: tuple[str, str] | None = None):
        base = settings.base_url.rstrip("/")
        self._query_endpoint = f"{base}/repositories/{settings.repository}"
        self._gsp_endpoint = f"{self._query_endpoint}/rdf-graphs/service"
        self._statements_endpoint = f"{self._query_endpoint}/statements"
        self._timeout = settings.timeout
        self._paths = paths
        self._auth = auth

    def snapshot(self) -> Graph:
        return self.construct(snapshot_query(self._paths.identity_rules,
                                             self._paths.ontology))

    def put_document(self, graph_uri: str, graph: Graph) -> None:
        # PUT rather than POST: re-running the pipeline over one file must leave
        # the store as it was, not accumulate a second copy of every triple.
        self._request(
            requests.put, self._gsp_endpoint, params={"graph": graph_uri},
            data=graph.serialize(format="turtle").encode("utf-8"),
            headers={"Content-Type": "text/turtle;charset=UTF-8"})

    def construct(self, sparql: str) -> Graph:
        graph = Graph()
        graph.parse(data=self._run(sparql, "text/turtle").text, format="turtle")
        return graph

    def select(self, sparql: str) -> list[dict]:
        rows = self._run(sparql, JSON_RESULTS).json()["results"]["bindings"]
        return [{k: v["value"] for k, v in row.items()} for row in rows]

    def ask(self, sparql: str) -> bool:
        return self._run(sparql, JSON_RESULTS).json()["boolean"]

    def size(self) -> int:
        return int(self._request(requests.get, f"{self._query_endpoint}/size").text)

    def clear(self) -> None:
        self._request(requests.post, self._statements_endpoint,
                      data={"update": "CLEAR ALL"})

    def _run(self, sparql: str, accept: str) -> requests.Response:
        return self._request(requests.post, self._query_endpoint,
                             data={"query": sparql}, headers={"Accept": accept})

    def _request(self, method, url: str, **kwargs) -> requests.Response:
        try:
            response = method(url, auth=self._auth, timeout=self._timeout, **kwargs)
        except requests.RequestException as error:
            raise StoreUnavailable(f"cannot reach GraphDB at {url}: {error}") from error
        if not response.ok:
            raise StoreUnavailable(_explain(response))
        return response
