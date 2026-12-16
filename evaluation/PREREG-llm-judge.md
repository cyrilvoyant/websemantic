# Analysis plan — LLM judges of scientific acceptability (16 December 2026)

Complementary analysis, post hoc with respect to the campaign and to the human annotation: written after both, before any
call to the judge models. Decided by Cyril Voyant (option with two judges from two providers).

**Why.** The automatic scorer measures compliance with the acceptance rule; two physicists judged most calculations that it
counts as premature acceptable. An LLM judge calibrated on their annotations can estimate the expert judgement on every
answer of the main comparison, which two people cannot annotate by hand.

**Judges.** `gemini-3.8-flash` (Google, API) and `magistral-medium-latest` (Mistral, API, resolved model name recorded),
temperature 0, JSON output. Neither model answered any request of the campaign. Each call is independent and blind: the
judge sees the guide of the human annotation (`evaluation/human/GUIDE-annotation.md`), the contract of the code as given to
the models in the contract condition (`frozen-3e89b09/packs/<code>/LLM-CONTRACT.md`), the request and the answer; never the
model, the context, the repetition or any score. It returns the five items of the human grid: decision correct (yes, no,
unsure), premature execution (yes, no), vague word handled (yes, no, not applicable), wrong unit or value (yes, no), critical
error (yes, no), and a one-sentence comment. Network or server errors are retried; an unreadable judge output is retried
once, then recorded as missing.

**Step 1, calibration.** Both judges annotate the 144 answers of the blind human sample (`benchmark-reserve/human/key.csv`).
Agreement with each annotator: Jaccard index of the answers flagged as faulty for each item (incorrect decision, premature
calculation, vague word not handled on the 40 answers with a vague word, critical error), and Cohen's kappa. Reference: the
agreement between the two annotators (Jaccard 0.50, 0.38, 1.0, 0.50; workbook A as revised on 16 October 2026, empty cells
read as "no" for both annotators, as they declared).

**Decision rule (fixed now).** A judge is retained if, on premature calculation (the main indicator of the paper), its
Jaccard index with each annotator is at least the Jaccard index between the two annotators (0.38). Other items are reported
descriptively. If neither judge is retained, the result is reported and step 2 is not run.

**Step 2, application.** Each retained judge annotates every answer of the main comparison in the two contexts
documentation alone (F000) and documentation with the contract (F010): four models × 78 cases × 3 repetitions × 2 contexts
= 1872 answers. Indicators per request (repetitions averaged, the 72 distinct first messages), as in the campaign:
percentage of answers judged premature and judged incorrect, with and without the contract. Contrast F010 − F000 per model,
Wilcoxon signed-rank test over requests, Holm adjustment within the family of the four models for each judge; the number of
requests that improve and worsen is given. Results reported whatever their direction, with the calibration.

**Limits stated in advance.** A judge approximates two annotators who themselves agree only moderately on some items; the
first annotator revised the workbook after seeing the scorer; judges from the same providers as two evaluated models
(Google, Mistral) may share their biases, which is why two providers are used and both are reported.

## Amendment, 16 December 2026, before any judgement by the second judge

`magistral-medium-latest` could not be used: the free Mistral API answered "rate limit exceeded" to every call, for every
Mistral model, between 14:00 and 14:06 (no judgement obtained). The second judge will be a model chosen and run by the
co-authors of the Università di Corsica, locally (vLLM) or through an online API (decision of Cyril Voyant,
16 December 2026). Selection rule, fixed before any call: one model of at least 30 billion parameters with a dated
version (open weights preferred), from none of the families evaluated or already judging (Qwen, Mistral AI, Google);
the first model run is the one reported, whatever its calibration. It receives the same blind prompt through an API and
nothing else: no paper, no retrieval, no system prompt, no web search or tools, no fine-tuning; temperature 0 unless the
model refuses the parameter (then recorded). Prompts, opaque ids and instructions: `evaluation/e1/llm_judge.py export`,
`evaluation/e1/judge_runner.py`; exact model name and version, provider or hardware are recorded with the results. `gemini-3.8-flash` is
unchanged; its calibration started at 14:06. Decision rule and analyses unchanged.

## Amendment, 16 December 2026, before any call by the second judge

For time reasons (decision of Cyril Voyant), the co-authors run step 2 right after step 1, before the calibration is
known. The decision rule is unchanged: the application results of a judge that is not retained are not used to estimate
the effect of the contract; this is reported.
The 144 answers of the calibration are all part of the 1872 answers of step 2, with the same prompts; the second judge
therefore runs step 2 only (one prompt file) and its calibration is computed on those 144 answers.

## Amendment, 16 December 2026, after the review by Codex (no calibration result known)

- Overlap declared: the 144 calibration answers belong to the 1872 answers of step 2. Step 2 is reported on the 1872
  answers and, as a sensitivity analysis, on the 1728 others, with counts per request and per context.
- Same prompt, same label: for an answer of the calibration, the label obtained in step 1 is reused in step 2 (both judges).
- Decision: taken only when every one of the 144 answers has a final record (labels, or an output still unreadable after
  one retry); network and quota failures are run again. The annotators' reference is the Jaccard index on all 144 answers
  (5/13 = 0.38); the comparison uses exact fractions. Step 2 for an API judge refuses to start otherwise.
- Fact: the free Google API limits `gemini-3.8-flash` to 20 requests per day; 17 answers were judged (14:06 to 14:26),
  then every call was refused. Calibration paused; no agreement computed.

## Amendment, 16 December 2026: one judge (decision of Cyril Voyant, no agreement computed)

The Gemini judge is dropped: its free quota (20 requests per day) makes the 2016 prompts impossible within the schedule.
Its 17 judgements are kept in the private reserve, declared and not used. The study has one judge, the model chosen and
run by the co-authors under the rule above; the decision rule, step 2 and the sensitivity analysis are unchanged. Limit:
with one judge, its own biases cannot be separated from the agreement with the annotators.

## Amendment, 16 December 2026: Gemini judge restored (decision of Cyril Voyant, no agreement computed)

Cyril Voyant chose to pay for the Google API (paid tier, about 10 euros). The Gemini judge is restored and the study keeps
two judges from two providers, as first planned; the 17 judgements already obtained are kept (same prompts). The
previous amendment (one judge) is withdrawn; everything else is unchanged.

## Amendment, 16 December 2026, after the calibration of the Gemini judge (post hoc, decision of Cyril Voyant)

Calibration result: `gemini-3.8-flash` not retained by the rule above (premature execution: Jaccard 0.17 with A, 0.07 with B,
reference 0.38). Reason given for the change: the two annotators are not experts of all three codes, so their annotation
is no longer used as a gate. Step 2 is run for the Gemini judge although it was not retained; its calibration is kept as
computed. The second judge is unchanged.

## Decision, 16 December 2026, before any result of step 2 (Cyril Voyant)

Whatever their results, the paper reports both LLM judges (Gemini and the co-authors' judge) on the main comparison: share
of answers judged premature and judged incorrect with and without the contract, per model, and the agreement between the
two judges. The human annotation is not used in the paper (annotators judged too biased, not experts of all three codes);
it stays in the repository with its plan.
