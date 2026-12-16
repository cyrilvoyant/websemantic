# Analysis plan: queried ontology (16 December 2026)

Complementary experiment, decided by Cyril Voyant on 16 December 2026 after the campaign, written before any call.

**Question.** Given whole in the context, the ontology did not help (Section 4.3 of the paper). Does the part of the same
ontology that a request calls for, retrieved by SPARQL at request time, help the model decide when to calculate, ask or
refuse? And does it add to the six generic rules, or match the contract compiled from the same description?

**Extract.** `evaluation/e1/ontology_extract.py`, applied to the campaign version of the ontology
(`evaluation/e1/frozen-packs-3e89b09/<code>/ontology.ttl`), with one rule for the three codes, from the request text only:
the software, its supported and excluded tasks and validity limits; an index of every parameter declared by its contract
(label, canonical unit); the full description of the parameters whose label words appear in the request (definition, unit,
quantity kind, bounds, default, derivation rule); the qualitative words of the request and the parameter-specific
conventions that use them (proposed value, acceptance required). Serialised as Turtle. Size over the 138 requests of the
three corpora: 1.0k to 4.5k characters (full ontology 30k to 118k). The rule is fixed now and not tuned after any answer.

**Contexts** (same instructions, documentation and frozen files as the campaign; the first three rebuild the campaign
contexts byte for byte, checked by their SHA-256):

| Code | Context |
|---|---|
| F000 | documentation alone |
| FROZEN-F100 | documentation + full ontology and SHACL rules (campaign F100) |
| Q | documentation + extract |
| G | documentation + six generic rules (campaign G) |
| QG | documentation + six generic rules + extract |
| FROZEN-F010 | documentation + contract (campaign F010) |

**Models and runs.** `gemini-3.5-flash-lite` (Google API, paid tier, provider default settings as in the campaign) and
`codestral-latest` (Mistral API, temperature 0), the two campaign models still available (the open models are no longer
installed). The 78 cases of the main comparison, three repetitions, all six contexts run in the same session (tag
`queried-20261216`), so that the contrasts do not mix dates or model versions.

**Measures.** The campaign scorer (`score_e1.py`), unchanged: correct decision, premature decision to calculate, vague word
handled. Unit: the unique first-turn request (72), repetitions averaged. Contrasts per model and indicator, Wilcoxon
signed-rank test over requests, Holm adjustment over the four contrasts of each model and indicator:

1. Q - F000: does the extract help?
2. Q - FROZEN-F100: extract against the whole ontology;
3. QG - G: does the extract add to the generic rules?
4. QG - FROZEN-F010: extract with rules against the contract (difference reported; no equivalence claimed).

Reported whatever their direction. Descriptive check: F000, G and FROZEN-F010 of this session against the campaign
(model drift). No LLM judge for this experiment.

**Limits stated in advance.** Two models only, both reached through an API; label matching is simple (a parameter whose
label words do not occur in the request appears only in the index); the extract format (Turtle) is that of the ontology,
not prose.
