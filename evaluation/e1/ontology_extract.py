"""Queried ontology: the part of the frozen ontology that a request calls for (plan: evaluation/PREREG-queried-ontology.md).

The extract is built by SPARQL from the campaign version of the pack ontology (frozen-packs-3e89b09/<code>/ontology.ttl),
with one fixed rule for the three codes, from the request text only (never the expected answer):
  1. always: the software, its supported and excluded tasks, its validity limits;
  2. always: an index of every parameter declared by its contract (label and canonical unit);
  3. parameters whose label words appear in the request: their full description (definition, unit, quantity kind,
     bounds, default, derivation rule, API variable);
  4. qualitative words of the request (preferred or alternative labels of the qualitative scale): the term and the
     parameter-specific conventions that use it (proposed value, acceptance required, source note).
The result is serialised as Turtle, like the full ontology given in the campaign.

    python ontology_extract.py <code> "<request>"     print the extract of one request
"""

import re
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import RDF, SKOS

HERE = Path(__file__).resolve().parent
FROZEN = HERE / "frozen-packs-3e89b09"
WS = Namespace("https://w3id.org/websemantic/ns#")
CONTRACT = {"tls": "TLSContract", "lqlequiv": "LQLContract", "pyrcel": "PyrcelContract"}
NEGATION = {"pas", "ne", "non", "sans", "jamais", "aucun", "aucune"}
STOP = {"dans", "avec", "pour", "sans", "plus", "moins", "type", "nombre", "valeur", "niveau", "taux", "temps"}


def norm(text):
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def words(text):
    return re.findall(r"[a-z0-9]+", norm(text))


@lru_cache(maxsize=None)
def graph(code):
    g = Graph()
    g.parse(FROZEN / code / "ontology.ttl", format="turtle")
    ns = dict(g.namespaces())
    if "ws" in ns:  # use the namespace actually declared in the file
        globals()["WS"] = Namespace(str(ns["ws"]))
    return g


def describe(g, subject, out, depth=2):
    """Copy the triples of a subject, following blank nodes and local nodes such as bounds (depth-limited)."""
    for p, o in g.predicate_objects(subject):
        out.add((subject, p, o))
        if depth and (o, None, None) in g and not isinstance(o, URIRef) or (depth and isinstance(o, URIRef)
                                                                                and (o, RDF.type, WS.Bound) in g):
            describe(g, o, out, depth - 1)


def labels(g, s):
    return [str(o) for p in (SKOS.prefLabel, SKOS.altLabel) for o in g.objects(s, p)]


def label_match(g, p, req_words):
    """A parameter is named when a word of 4 letters or more of one of its labels (outside a short stoplist) shares its
    first five letters (or the whole word if shorter) with a word of the text."""
    label_words = {w for lab in labels(g, p) for w in words(lab) if len(w) >= 4 and w not in STOP}
    return any(rw.startswith(lw[:5]) for lw in label_words for rw in req_words)


def extract(code, request):
    g = graph(code)
    contract = WS[CONTRACT[code]]
    out = Graph()
    for prefix, ns in g.namespaces():
        out.bind(prefix, ns)
    req_words = set(words(request))
    req_norm = " " + " ".join(words(request)) + " "

    # 1. software, tasks, validity limits
    for sw in g.subjects(WS.hasContract, contract):
        out.add((sw, RDF.type, WS.Software))
        out.add((sw, WS.hasContract, contract))
    for p in (WS.supportsTask, WS.excludesTask):  # tasks are declared by the contract
        for t in g.objects(contract, p):
            out.add((contract, p, t))
            describe(g, t, out, 0)
    for lim in g.objects(contract, WS.declaresValidityLimit):
        out.add((contract, WS.declaresValidityLimit, lim))
        describe(g, lim, out, 0)

    # 2. index of declared parameters; 3. full description of the matched ones
    q = """SELECT ?p WHERE { ?c ws:declaresParameter ?p }"""
    params = [r.p for r in g.query(q, initNs={"ws": WS}, initBindings={"c": contract})]
    matched = []
    for p in params:
        out.add((contract, WS.declaresParameter, p))
        for o in g.objects(p, SKOS.prefLabel):
            out.add((p, SKOS.prefLabel, o))
        for o in g.objects(p, WS.canonicalUnit):
            out.add((p, WS.canonicalUnit, o))
        if label_match(g, p, req_words):
            matched.append(p)
            describe(g, p, out)

    # 4. qualitative words and their conventions, segment by segment: a convention is given only for a parameter matched
    #    in the same coordinated segment as the word (split on punctuation and coordinating "et", "ou", "mais");
    #    a word without such a parameter is given alone, with no proposed value (corrected after review, 16 December 2026).
    segments = [" " + " ".join(words(seg)) + " " for seg in re.split(r"[,;.:!?()]|\bet\b|\bou\b|\bmais\b", norm(request))]
    for term in g.subjects(RDF.type, WS.QualitativeTerm):
        forms = [" " + " ".join(words(lab)) + " " for lab in labels(g, term) if words(lab)]
        for seg in segments:
            if not any(f in seg for f in forms):
                continue
            describe(g, term, out, 0)
            seg_words = set(words(seg))
            if seg_words & NEGATION:  # negated or ambiguous segment: the word alone, no convention
                continue
            for m in g.subjects(WS["term"], term):
                for p in g.objects(m, WS.appliesTo):
                    if p in params and label_match(g, p, seg_words):
                        describe(g, m, out, 0)
    return out.serialize(format="turtle"), [str(p).split("#")[-1] for p in matched]


if __name__ == "__main__":
    ttl, matched = extract(sys.argv[1], sys.argv[2])
    print(ttl)
    print("# matched parameters:", matched, file=sys.stderr)
