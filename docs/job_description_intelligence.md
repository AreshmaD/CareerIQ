# CareerIQ — Job Description Intelligence

## Overview

CareerIQ converts unstructured job descriptions into
structured, source-grounded qualification profiles using
a local LLM and deterministic verification.

## Technology

- GPT-OSS 20B through Ollama
- Python and Pydantic
- FastAPI
- SQLAlchemy and SQLite
- Pytest

## Architecture

1. Text and HTML preprocessing
2. Structured LLM extraction
3. Metadata normalization
4. Source-grounded evidence recovery
5. Strict evidence verification
6. Requirement classification
7. Skill relationship verification
8. Experience and education verification
9. Qualification filtering
10. Skill group reconstruction
11. Completeness safeguards
12. Cross-field deduplication
13. Version-aware persistence and caching

## Evaluation Results

### Original Development Benchmark

- Unique job descriptions: 7
- Raw individual skill F1: 100%
- Raw fully correct skill group F1: 72%
- Raw experience F1: 75%
- Raw education F1: 50%

### Pipeline v1.4 Offline Replay

- Saved model responses evaluated: 14
- Unique job descriptions: 7
- Skill precision: 100%
- Skill recall: 100%
- Skill F1: 100%
- Skill group F1: 100%
- Fully correct group F1: 100%
- Requirement classification accuracy: 100%
- Relationship accuracy: 100%
- Experience F1: 100%
- Education F1: 100%
- Review detection accuracy: 100%
- Additional AI calls: 0

### Pipeline v1.5 Safety Evaluation

- Fault injection scenarios: 12
- Passed: 12
- Failed: 0
- Pass rate: 100%
- Unsafe verification gate passes: 0
- Profiles eligible for automatic matching: 0

## Key Engineering Improvements

- Deterministic correction of requirement relationships
- Recovery of malformed source evidence
- Reconstruction of split skill groups
- Removal of redundant experience requirements
- Normalization of explicit null placeholders
- Detection of incomplete singleton skill groups
- Preservation of original model outputs
- Version-aware cache invalidation

## Known Limitations

- The development benchmark contains only seven unique
  synthetic job descriptions.
- Replay results do not establish generalization.
- Evidence recovery supports limited linguistic patterns.
- Semantic completeness is not guaranteed.
- Negated or ambiguous claims may remain in profiles
  flagged for human review.
- Prompt injection detection is heuristic.
- Automatic matching remains disabled.
- Pipeline v1.5 has not been independently live-benchmarked.

## Deferred Work

Independent holdout evaluation, repeated live inference
and broader adversarial testing are deferred to Phase 9.

## Release Decision

The job description intelligence component is suitable
for continued MVP development, with existing safeguards
and human review requirements maintained.

It is not certified for autonomous production decisions.