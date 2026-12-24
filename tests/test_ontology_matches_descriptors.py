"""The ontology and the descriptors describe the same parameters.

The TLS vocabulary is generated from its descriptor (tools/export_tls_contract.py). The common core, the LQL-Equiv and
pyrcel extensions and the SHACL shapes are written by hand: each parameter of the descriptor names its concept, which must
exist in the ontology with the same unit. The parameters without a concept are listed, so that a new gap makes a test fail.
"""

from pathlib import Path

import pytest
import yaml
from rdflib import Graph
from rdflib.namespace import RDF

from websemantic.registry import load_descriptor
from websemantic.semantics import WS, vocabulary

ROOT = Path(__file__).resolve().parents[1]
WITHOUT_CONCEPT = {
    "lqlequiv": {"scenario_scope"},
    "pyrcel": {"bins", "accom", "t_end", "output_dt", "terminate", "terminate_depth"},
}


def test_tls_vocabulary_is_generated_from_the_descriptor():
    published = Graph().parse(ROOT / "ontology/tls-vocabulary.ttl")
    assert not set(vocabulary(load_descriptor(ROOT, "tls"))) - set(published)


@pytest.mark.parametrize("dom", ["lqlequiv", "pyrcel"])
def test_hand_written_extension_has_the_same_names_and_units(dom):
    descriptor = yaml.safe_load((ROOT / "descriptors" / dom / "descriptor.yaml").read_text(encoding="utf-8"))
    parameters = {n: s for g in ("inputs", "experiment") for n, s in (descriptor.get(g) or {}).items()}
    graph = Graph().parse(ROOT / "ontology/core.ttl").parse(ROOT / "ontology" / f"{dom}.ttl")
    assert {n for n, s in parameters.items() if not s.get("ontology_concept")} == WITHOUT_CONCEPT[dom]
    for name, spec in parameters.items():
        if name in WITHOUT_CONCEPT[dom]:
            continue
        concept = WS[spec["ontology_concept"]]
        assert (concept, RDF.type, WS.ParameterDefinition) in graph, name
        units = {str(unit).rsplit("/", 1)[-1] for unit in graph.objects(concept, WS.canonicalUnit)}
        if spec.get("unit"):
            assert units == {spec["unit"].split(":")[-1]}, name
