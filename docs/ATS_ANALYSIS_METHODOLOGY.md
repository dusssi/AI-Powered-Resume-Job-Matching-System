# Deterministic ATS-style analysis

`backend/app/services/ats_analysis.py` provides a deterministic analysis aid.
It does not call an LLM and does not claim to reproduce a proprietary ATS.
The current milestone is service-only; later milestones will connect it to
owner-scoped resume and job-snapshot data.

## Job description parsing

- Recognizes common required, preferred, responsibility, and qualification
  section headings plus explicit required/preferred phrases.
- Extracts skills from a controlled alias map and canonicalizes duplicate
  spellings (for example, `Postgres` to `postgresql`).
- Keeps skills with no clear required/preferred cue in `mentioned_skills`;
  they are not silently upgraded into requirements.
- Extracts years-of-experience phrases, qualification statements,
  responsibility sentences, and up to 20 repeated/high-salience content
  words using stable frequency and alphabetical tie-breaking.
- The parser is heuristic. It may miss or misclassify requirements in unusual
  job-description formats; parsed requirements should be visible to candidates.

## Candidate evidence and scoring

Profile skills, extracted resume text, work-history records, education, and
certification entries are treated as candidate-provided evidence. They are
not independently verified facts. Exact skill matches carry source labels.
Phrase overlap can be marked `partially_matched` for human review and is
credited at half weight. Requirements with no evidence source are not scored
as missing; if a source exists and no match is found, the requirement is
reported as missing.

| Dimension | Weight | Deterministic method |
| --- | ---: | --- |
| Required skills | 30% | Exact canonical skill mentions; partial phrase overlap receives half credit |
| Keyword coverage | 20% | Candidate evidence containing each of up to 20 selected job-description content words |
| Experience relevance | 20% | Literal overlap with responsibility terms and, when available, reported years versus job minimum |
| Preferred skills | 10% | Same matching rule as required skills |
| Qualifications | 10% | Exact or partial statement overlap against resume, education, and certification text |
| Formatting/readability | 10% | Extracted-text length, standard section headings, conventional bullets, line length, and replacement characters |

Each score is on a 0–100 scale. Dimensions that cannot be evaluated are
excluded and the remaining weights are renormalized. Formatting checks use
extracted text only and cannot assess visual layout. Experience and
qualification phrase overlap are not semantic assessment or credential
verification. An overall score is omitted when no dimension can be evaluated.

The service emits the parser method, score dimension explanations, evidence
source labels, missing/partial requirements, and a methodology disclosure
with every result. Future API/UI milestones must preserve those caveats and
must never represent the score as an employer decision or an ATS pass-rate
prediction.
