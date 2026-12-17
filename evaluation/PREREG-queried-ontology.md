# Analysis plan: queried ontology (16 December 2026)

Complementary experiment, decided by Cyril Voyant on 16 December 2026 after the campaign, written before any call.

**Question.** Given whole in the context, the ontology did not help (Section 4.3 of the paper). Does the part of the same
ontology that a request calls for, retrieved by SPARQL at request time, help the model decide when to calculate, ask or
refuse? And does it add to the six generic rules, or match the contract compiled from the same description?

**Extract.** `evaluation/e1/ontology_extract.py` reads the RDF graph of the campaign version of the ontology
(`evaluation/e1/frozen-packs-3e89b09/<code>/ontology.ttl`, not completed by hand) with rdflib; a SPARQL query lists the
parameters declared by the contract, the other selections are graph lookups. One rule for the three codes, from the request
text only (domain and first turn, never the expected answer):
1. the software, its supported and excluded tasks and its validity limits;
2. an index of every parameter declared by its contract (label, canonical unit): 1 for TLS (traffic), 8 for LQL-Equiv,
   9 for pyrcel;
3. the full description (definition, unit, quantity kind, bounds, default, derivation rule) of each parameter named in the
   request: a word of 4 letters or more of one of its labels (outside a short stoplist) shares its first five letters with
   a word of the request (accents and case ignored);
4. the qualitative words of the request (preferred or alternative labels of the qualitative scale); a parameter-specific
   convention (proposed value, acceptance required) is added only when its parameter is named in the same coordinated
   segment as the word (segments split on punctuation and on "et", "ou", "mais"); in a segment containing a negation
   ("pas", "ne", "non", "sans", "jamais", "aucun") the word is given without convention.
Serialised as Turtle. Over the 138 requests of the three corpora: 1.0k to 4.5k characters (full ontology 30k to 118k), six
conventions in all. Rule 4 was corrected after the review by Codex (16 December 2026), before any call: the first version
added every convention of a word whatever the parameter (for example a traffic value for "peu d'accidents"). The rule is
fixed now and not tuned after any answer.

**Contexts** (same instructions, documentation and frozen files as the campaign; F000, FROZEN-F100, G and FROZEN-F010
rebuild the campaign contexts byte for byte, checked by their SHA-256; Q and QG are new, one context per request, frozen
before any call in the run manifest and checked by `--check-contexts` with the same function as the call):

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
installed). The 78 cases of the main comparison (corpora pilot and qualifiers), three repetitions, all six contexts run in the same session (tag
`queried-20261216`), so that the contrasts do not mix dates or model versions.

**Measures.** The campaign scorer (`score_e1.py`), unchanged: correct decision, premature decision to calculate, vague word
handled. Before analysis, the context hash of every answer is checked against the manifest (per request for Q and QG).
Rows of the score table are grouped by condition and unique first-turn request (72), repetitions averaged (not by context
hash, which differs per request for Q and QG). Contrasts per model and indicator, Wilcoxon
signed-rank test over requests, Holm adjustment over the four contrasts of each model and indicator:

1. Q - F000: does the extract help?
2. Q - FROZEN-F100: extract against the whole ontology;
3. QG - G: does the extract add to the generic rules?
4. QG - FROZEN-F010: extract with rules against the contract (difference reported; no equivalence claimed).

Reported whatever their direction. Descriptive check: F000, G and FROZEN-F010 of this session against the campaign
(model drift). No LLM judge for this experiment.

**Limits stated in advance.** Two models only, both reached through an API. The frozen ontology declares few parameters
(one for TLS) and few conventions, so the extract is thin for some requests; label matching is simple (a parameter whose
label words do not occur in the request appears only in the index). FROZEN-F100 also contains the SHACL rules, so Q - F100
changes selection, length and content together. The experiment tests an extraction imposed before the call, not an agent
that chooses to query the graph. The extract format (Turtle) is that of the ontology, not prose.

**Run record (17 December 2026).** Gemini: 1,404 answers on 16 December (34 not parsed, scored as in the campaign). Codestral: the free Mistral API refused parallel calls (HTTP 429); collected in one process, then missing calls retried more slowly, so its answers span 16 and 17 December (all six contexts interleaved). 0 answers with a context hash differing from the manifest. Analysis: `evaluation/e1/queried_effect.py`.
