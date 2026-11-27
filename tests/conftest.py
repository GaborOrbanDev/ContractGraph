import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

RULES = ROOT / "schema" / "identity.yaml"
ONTOLOGY = ROOT / "schema" / "contract-ontology.ttl"

PREAMBLE = """
@prefix cg:  <http://example.org/contractgraph#> .
@prefix cgv: <http://example.org/contractgraph/vocab#> .
@prefix ex:  <http://example.org/contractgraph/extraction#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""
