# Independent filing relevance review

Read-only [batch review packet](review-packets/filings.html) displays all 287
judgments with exact candidate text and proposed/human fields. It writes no
approvals. Record decisions in the JSON below; uncertain cases remain pending.

Open `data/evaluation/filings-v2-review.json`. All documents are fictional. The
agent's proposed grades are suggestions, not human judgments. Original v1 metrics
remain in `data/processed`; v2 corpus/split/gates were frozen before measurement.

For each judgment, read the question, target company, cutoff, filing identity and
exact candidate excerpt. Set `human_approved_relevance_grade` to 0 (irrelevant or
ineligible), 1 (contextual/partial) or 2 (directly relevant). Wrong-company and
future-accepted filings must receive 0 even when their language matches.

Set `human_review_status` to `approved` when accepting the proposed grade,
`corrected` when changing it, or `rejected` with grade 0. Enter your actual name
in `reviewer`; explain corrections/ambiguity in `reviewer_notes`. Leave uncertain
rows `pending`. Never copy proposed grades into approved fields automatically.
Do not change query/source text or the dataset SHA-256. Corrections to corpus or
queries require a separately versioned dataset and a new frozen split.

The release gate remains unsatisfied while any required judgment is pending,
missing, malformed, or lacks a named independent reviewer. Implementation and
the offline demonstration can proceed while review is pending. The small synthetic
held-out split still does not establish real-issuer investment research accuracy.
