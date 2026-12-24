# Changelog

Versions follow MAJOR.MINOR.PATCH; each version has a git tag `vX.Y.Z`. Archived versions have a Zenodo DOI under
the concept DOI [10.5281/zenodo.23238902](https://doi.org/10.5281/zenodo.23238902).

## Unreleased (web app 0.3.x, 2026-10-11)

- **Public web app** ([Hugging Face Space](https://huggingface.co/spaces/CyrilVoyant/websemantic), `webapp/`) and Cloudflare relay (`relay/`).
- **LQL-Equiv workbench** (`src/websemantic/lql_workbench.py`), all computed by the pinned library:
  - several organs at risk and several schedules;
  - maximum dose per session without exceeding any organ's EQD2;
  - minimum organ dose for the same tumour effect;
  - biologically equivalent resumption after an interruption (`lql_interruption.py`).
- **Ontology:**
  - French and common names of the LQL organs and tumour sites (`skos:altLabel`);
  - anatomical groups used by the app.
- **Descriptors:** English expressions for the qualitative conventions (values unchanged).
- **Phone (app 0.3.13):**
  - input and section bar fixed at the bottom, above the keyboard;
  - the view follows the newest message, with the results below it;
  - no pull-to-refresh;
  - the conversation survives a reload of the tab (kept in the browser only);
  - wide tables scroll inside their frame;
  - installable (manifest, icons).
- **SHACL in the browser (app 0.3.14):** every LQL-Equiv scenario is checked by the ontology's shapes (`ontology/shapes.ttl`, pyshacl, pinned pure-Python packages loaded after the codes) before it is computed; a violation stops the calculation and names the parameter (`src/websemantic/scenario_check.py`). TLS parameters are not mapped to ontology concepts in this version.
- **Review corrections (app 0.3.17):** maximum dose reported with the limiting organ's obtained EQD2 and the author's declared tolerance (±0.5 Gy); organs without a value named; minimum organ dose ranked only on candidates with every organ, among the session counts examined, with the tumour gap; no LQL-Equiv computation unless the SHACL check conforms (unavailable rules block); scope of the check stated (reference schedule for searches; a total dose is checked only when stated); trace reset for examples and workbench state in the trace; session snapshot tied to the bundle, validated, and removed when it cannot be saved.
- **Maximum dose (app 0.3.18):** the highest dose per session on the 0.01 Gy grid that keeps every organ at most 0.5 Gy above its reference EQD2 (declared tolerance), every organ checked at that dose and the next grid step shown to exceed; no global dose while an organ has no value (`lql_interruption._admissible`).
- **Ontology alignments (app 0.3.19):** `ontology/alignments.ttl` places the core under CodeMeta (schema.org), the Software Ontology (SWO) and SOSA/SSN with `rdfs:subClassOf` / `rdfs:subPropertyOf` only, no equivalence; run graphs now type the run as `wsem:Execution` and the pinned code as `wsem:Software`, so that a run reads as a SOSA observation by the pinned code (`tests/test_alignments.py`); the free-text aggregation note of an output table is now `wsem:aggregationNote`, so that a table is no longer inferred to be an output variable through the domain of `wsem:aggregation`. No change to the computations.
- **Documentation corrected:** the contracts, the FAIR tables and the TLS vocabulary are generated from the descriptors; the ontology core, its LQL-Equiv and pyrcel extensions and the SHACL shapes are written by hand (earlier texts said that all were generated). A new test compares their names and units with the descriptors.
- **Paper.** The paper refers to version 0.2.6 and to the frozen experiments; this line evolves separately.

## 0.2.6 — 2026-10-10

- Licence MIT from this version on (0.2.0 to 0.2.5 remain under PolyForm Noncommercial 1.0.0).
- Ontology 0.2.6 declares the MIT licence. DOI [10.5281/zenodo.23281295](https://doi.org/10.5281/zenodo.23281295).

## 0.2.5 — 2026-10-10

- Packaging for PyPI (`pip install websemantic`): version, author, URLs, short description; manual Trusted Publishing
  workflow, no stored token.
- SECURITY.md and CONTRIBUTING.md; DOI and PyPI badges in the README.

## 0.2.4 — 2026-10-10

- SHACL checks of returned scenarios: grouped values (objects, lists, dotted and indexed paths) are flattened before
  mapping, without completing any value; unit tests. Upgrade if you reuse `evaluation/e1/validate_answers.py`: the
  previous mapping reported complete groups as incomplete.
- Sensitivity of the contract effect to unparseable answers; spoken-request case archives the Python validation and the
  SHACL checks.
- Ontology 0.2.4: version-independent bibliographic citation.

## 0.2.3 — 2026-10-10

- Ontology IRI `https://w3id.org/websemantic/ns` (hash namespace without `#`). FOOPS! 1.0 on 24 checks.
  DOI [10.5281/zenodo.23276942](https://doi.org/10.5281/zenodo.23276942).

## 0.2.2 — 2026-10-10

- Preferred prefix `wsem` (registered in prefix.cc), ontology logo, data catalogue annotation.

## 0.2.1 — 2026-10-09

- Persistent namespace `https://w3id.org/websemantic/ns#` for the ontology, shapes, contracts and packs.
- Evaluation: preregistered controls (ontology length, generic clarification policy, held-out requests), hallucination
  analysis, full-precision p-values before Holm, ToolRosella baseline scripts, spoken-request case.

## 0.2.0 — 2026-10-08

- First archived release: descriptors, generated contracts, core ontology with SHACL rules and FAIR metadata for three
  unchanged codes at pinned revisions (TLS, LQL-Equiv, pyrcel); validation gate; evaluation harness.
  DOI [10.5281/zenodo.23238903](https://doi.org/10.5281/zenodo.23238903).
