import { useState } from "react";

import {
  useQuery,
  useMutation,
  useQueryClient,
  useIsMutating,
} from "@tanstack/react-query";

import {
  CheckCircle2,
  AlertCircle,
  Database,
  RefreshCw,
  Target,
  BookOpen,
} from "lucide-react";

import {
  getMatchingStatus,
  calculateCompatibility,
  getSavedCompatibility,
} from "/src/api/compatibility.js";

import "/src/components/compatibility.css";


const STATUS_LABELS = {
  satisfied: "Satisfied",
  not_evidenced: "Not evidenced",
  uncertain: "Needs review",
};

const PRIORITY_LABELS = {
  high: "High priority",
  medium: "Medium priority",
  review: "Needs review",
  informational: "Informational",
};


function formatLabel(value) {
  return String(value ?? "")
    .replaceAll("_", " ")
    .replace(/^./, (letter) => letter.toUpperCase());
}


function formatPercentage(value) {
  if (value === null || value === undefined) {
    return "Unavailable";
  }

  return `${Number(value).toFixed(1)}%`;
}


function getErrorMessage(error) {
  const detail = error?.response?.data?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  return (
    detail?.message ||
    error?.message ||
    "An unexpected error occurred."
  );
}


// ================================================
// QUALIFICATION STATUS
// ================================================

function QualificationStatus({ status }) {
  return (
    <span className={`cq-status cq-${status}`}>
      {status === "satisfied" ? (
        <CheckCircle2 size={15} />
      ) : (
        <AlertCircle size={15} />
      )}

      {STATUS_LABELS[status] || formatLabel(status)}
    </span>
  );
}


// ================================================
// COMPATIBILITY SUMMARY
// ================================================

function CompatibilitySummary({ compatibility }) {
  const {
    score,
    lower_bound,
    upper_bound,
    assessed_coverage,
  } = compatibility;

  const hasScore = score !== null && score !== undefined;

  const hasRange =
    lower_bound !== null &&
    lower_bound !== undefined &&
    upper_bound !== null &&
    upper_bound !== undefined;

  return (
    <div className="cq-summary">
      <div className="cq-summary-grid">

        <div className="cq-metric">
          <span>
            {hasScore
              ? "Qualification alignment"
              : hasRange
                ? "Alignment bounds"
                : "Overall compatibility"}
          </span>

          <strong className="cq-score">
            {hasScore
              ? formatPercentage(score)
              : hasRange
                ? `${formatPercentage(lower_bound)} – ${formatPercentage(upper_bound)}`
                : "Insufficient information"}
          </strong>
        </div>

        <div className="cq-metric">
          <span>Assessed coverage</span>

          <strong>
            {formatPercentage(assessed_coverage)}
          </strong>
        </div>

      </div>

      {hasRange && (
        <>
          <div
            className="cq-score-track"
            role="img"
            aria-label={
              `Confirmed alignment ${lower_bound} percent, ` +
              `unresolved ${upper_bound - lower_bound} percent`
            }
          >
            <div
              className="cq-score-confirmed"
              style={{ width: `${lower_bound}%` }}
            />

            <div
              className="cq-score-uncertain"
              style={{
                width: `${Math.max(
                  0,
                  upper_bound - lower_bound
                )}%`,
              }}
            />

            <div
              className="cq-score-missing"
              style={{
                width: `${Math.max(0, 100 - upper_bound)}%`,
              }}
            />
          </div>

          <div className="cq-legend">
            <span>
              <i className="cq-dot cq-score-confirmed" />
              Confirmed
            </span>

            <span>
              <i className="cq-dot cq-score-uncertain" />
              Unresolved
            </span>

            <span>
              <i className="cq-dot cq-score-missing" />
              Not evidenced
            </span>
          </div>
        </>
      )}

      <p>{compatibility.explanation}</p>

      <small>
        This analysis measures documented qualification
        alignment, not the probability of receiving a job offer.
      </small>
    </div>
  );
}


// ================================================
// QUALIFICATION BREAKDOWN
// ================================================

function QualificationBreakdown({ compatibility }) {
  const categories = [
    compatibility.required,
    compatibility.preferred,
    compatibility.unspecified,
  ].filter(Boolean);

  return (
    <section className="cq-section">
      <h3>Qualification breakdown</h3>

      <div className="cq-table-wrapper">
        <table className="cq-table">
          <thead>
            <tr>
              <th>Category</th>
              <th>Total</th>
              <th>Satisfied</th>
              <th>Not evidenced</th>
              <th>Uncertain</th>
            </tr>
          </thead>

          <tbody>
            {categories.map((category) => (
              <tr key={category.level}>
                <td>{formatLabel(category.level)}</td>
                <td>{category.total}</td>
                <td>{category.satisfied}</td>
                <td>{category.not_evidenced}</td>
                <td>{category.uncertain}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <small>
        Unspecified qualifications are excluded from
        weighted compatibility scoring.
      </small>
    </section>
  );
}


// ================================================
// SUPPORTING EVIDENCE
// ================================================

function EvidenceSection({
  jobEvidence = [],
  resumeEvidence = [],
  candidateEvidence = [],
}) {
  if (
    !jobEvidence.length &&
    !resumeEvidence.length &&
    !candidateEvidence.length
  ) {
    return null;
  }

  return (
    <details className="cq-evidence">
      <summary>View supporting evidence</summary>

      {jobEvidence.length > 0 && (
        <div>
          <h4>Job description evidence</h4>

          {jobEvidence.map((quote, index) => (
            <blockquote key={index}>{quote}</blockquote>
          ))}
        </div>
      )}

      {resumeEvidence.length > 0 && (
        <div>
          <h4>Resume evidence</h4>

          {resumeEvidence.map(([skill, quote], index) => (
            <blockquote key={index}>
              <strong>{skill}</strong>: {quote}
            </blockquote>
          ))}
        </div>
      )}

      {candidateEvidence.length > 0 && (
        <div>
          <h4>Additional candidate evidence</h4>

          {candidateEvidence.map((record, index) => (
            <div key={index}>
              {(record.evidence || []).map((quote, i) => (
                <blockquote key={i}>{quote}</blockquote>
              ))}
            </div>
          ))}
        </div>
      )}
    </details>
  );
}


// ================================================
// SKILL QUALIFICATIONS
// ================================================

function SkillQualifications({ groups = [] }) {
  if (!groups.length) {
    return null;
  }

  return (
    <section className="cq-section">
      <h3>Technical skill qualifications</h3>

      {groups.map((group, index) => {
        const separator =
          group.relationship === "all_of"
            ? " AND "
            : group.relationship === "any_of"
              ? " OR "
              : ", ";

        return (
          <div className="cq-item" key={index}>

            <div className="cq-item-heading">
              <div>
                <strong>
                  {group.skills.join(separator)}
                </strong>

                <div className="cq-muted">
                  {formatLabel(group.level)}
                  {" · "}
                  {formatLabel(group.relationship)}
                </div>
              </div>

              <QualificationStatus status={group.status} />
            </div>

            <p>{group.explanation}</p>

            {group.matches.map((match, matchIndex) => (
              <div className="cq-match-row" key={matchIndex}>
                <span>{match.required_skill}</span>

                <span>
                  {match.resume_skill || "No match identified"}
                </span>

                <span className="cq-muted">
                  {formatLabel(match.match_type)}
                </span>

                {match.similarity !== null && (
                  <small>
                    Similarity: {match.similarity.toFixed(3)}
                  </small>
                )}
              </div>
            ))}

            <EvidenceSection
              jobEvidence={group.job_evidence}
              resumeEvidence={group.resume_evidence}
            />

          </div>
        );
      })}
    </section>
  );
}


// ================================================
// OTHER QUALIFICATIONS
// ================================================

function OtherQualifications({ requirements = [] }) {
  if (!requirements.length) {
    return null;
  }

  return (
    <section className="cq-section">
      <h3>Education, experience and other qualifications</h3>

      {requirements.map((item, index) => {
        const requirement = item.requirement || {};

        const description =
          requirement.description ||
          requirement.name ||
          requirement.degree ||
          formatLabel(item.category);

        return (
          <div className="cq-item" key={index}>

            <div className="cq-item-heading">
              <div>
                <strong>{description}</strong>

                <div className="cq-muted">
                  {formatLabel(item.category)}
                  {" · "}
                  {formatLabel(item.level)}
                </div>
              </div>

              <QualificationStatus status={item.status} />
            </div>

            <p>{item.explanation}</p>

            <EvidenceSection
              jobEvidence={requirement.evidence || []}
              candidateEvidence={item.candidate_evidence}
            />

          </div>
        );
      })}
    </section>
  );
}


// ================================================
// SKILL GAP REPORT
// ================================================

function SkillGapReport({ report }) {
  const gaps = report.gaps || [];

  const metrics = [
    ["High priority", report.high_priority_count],
    ["Preferred gaps", report.medium_priority_count],
    ["Needs review", report.review_count],
    ["Informational", report.informational_count],
  ];

  return (
    <section className="cq-section">

      <h3>
        <BookOpen size={18} />
        Personalized qualification gaps
      </h3>

      <div className="cq-gap-grid">
        {metrics.map(([label, count]) => (
          <div className="cq-metric" key={label}>
            <span>{label}</span>
            <strong>{count ?? 0}</strong>
          </div>
        ))}
      </div>

      {gaps.length === 0 ? (
        <div className="cq-empty">
          <CheckCircle2 size={20} />

          <div>
            <strong>No gaps identified</strong>

            <p>
              No gaps were detected among the evaluated
              qualifications. This does not establish that
              every employer qualification has been met.
            </p>
          </div>
        </div>
      ) : (
        gaps.map((gap, index) => (
          <div className="cq-item" key={index}>

            <div className="cq-item-heading">
              <div>
                <strong>{gap.requirement}</strong>

                <div className="cq-muted">
                  {formatLabel(gap.category)}
                  {" · "}
                  {formatLabel(gap.level)}
                </div>
              </div>

              <span
                className={`cq-priority cq-priority-${gap.priority}`}
              >
                {PRIORITY_LABELS[gap.priority]}
              </span>
            </div>

            <p>{gap.recommended_action}</p>

            {gap.not_evidenced_skills?.length > 0 && (
              <p>
                <strong>Skills not evidenced: </strong>
                {gap.not_evidenced_skills.join(", ")}
              </p>
            )}

            {gap.semantic_candidates?.map((candidate, i) => (
              <p key={i} className="cq-muted">
                Related skill: {candidate.resume_skill}
                {" — "}
                equivalence not established.
              </p>
            ))}

            <EvidenceSection
              jobEvidence={gap.job_evidence}
              resumeEvidence={gap.resume_evidence}
              candidateEvidence={gap.candidate_evidence}
            />

          </div>
        ))
      )}
    </section>
  );
}


// ================================================
// COMPLETE MATCHING REPORT
// ================================================

function MatchingReport({ result }) {
  const report = result.report;

  const groups = report.qualifications.skill_groups || [];

  const satisfiedCount = groups.filter(
    (group) => group.status === "satisfied"
  ).length;

  return (
    <div className="cq-report">

      <div className="cq-report-meta">
        <Database size={16} />

        <span>
          Saved report #{result.id}
          {" · "}
          Resume #{result.resume_id}
          {" · "}
          Job #{result.job_id}
        </span>
      </div>

      {result.analysis_mode === "provisional" && (
        <div className="cq-warning">
          <AlertCircle size={20} />

          <div>
            <strong>Provisional analysis</strong>

            <p>
              Outstanding verification issues remain.
              Human acknowledgement does not establish
              automated verification.
            </p>
          </div>
        </div>
      )}

      <div className="cq-summary-grid">
        <div className="cq-metric">
          <span>Satisfied skill groups</span>
          <strong>{satisfiedCount}/{groups.length}</strong>
        </div>

        <div className="cq-metric">
          <span>Identified gaps</span>
          <strong>{report.skill_gaps.gaps.length}</strong>
        </div>
      </div>

      <CompatibilitySummary
        compatibility={report.compatibility}
      />

      <QualificationBreakdown
        compatibility={report.compatibility}
      />

      <SkillQualifications groups={groups} />

      <OtherQualifications
        requirements={
          report.qualifications.other_requirements
        }
      />

      <SkillGapReport report={report.skill_gaps} />

    </div>
  );
}


// ================================================
// AUTHORIZED MATCHING WORKSPACE
// ================================================

function AuthorizedMatching({
  jobId,
  status,
  checking,
}) {
  const queryClient = useQueryClient();

  const [consent, setConsent] = useState(false);

  const provisional =
    status.analysis_mode === "provisional";

  const cacheKey = status.expected_cache_key;

  const canProceed = !provisional || consent;

  const queryPrefix = ["matching-readiness", jobId];

  const reportKey = [
    ...queryPrefix,
    "report",
    cacheKey,
  ];

  const matchingMutation = useMutation({
    mutationFn: () =>
      calculateCompatibility(
        jobId,
        cacheKey,
        provisional && consent
      ),

    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: queryPrefix,
      }),
  });

  const savedReport = useQuery({
    queryKey: reportKey,

    queryFn: ({ signal }) =>
      getSavedCompatibility(
        jobId,
        provisional && consent,
        signal
      ),

    enabled:
      status.has_saved_result &&
      canProceed &&
      !checking &&
      !matchingMutation.isPending,

    retry: false,

    refetchOnWindowFocus: true,
  });

  const busy =
    checking ||
    matchingMutation.isPending ||
    savedReport.isFetching;

  const currentReport =
    canProceed &&
    !busy &&
    !savedReport.isError &&
    status.has_saved_result &&
    savedReport.data?.cache_key === cacheKey
      ? savedReport.data
      : null;

  return (
    <>
      <div className="cq-meta">
        Active resume #{status.resume_id}
        {" · "}
        {provisional ? "Provisional matching" : "Standard matching"}
      </div>

      {provisional && (
        <div className="cq-warning">
          <AlertCircle size={20} />

          <div>
            <strong>Provisional matching available</strong>

            <p>
              The current profile review has been
              acknowledged. Some qualification information
              remains uncertain.
            </p>

            {(status.review_context || []).map(
              (review, index) => (
                <div key={index}>
                  <strong>
                    {formatLabel(review.profile_type)}
                    {" · Review #"}
                    {review.review_id}
                  </strong>

                  <ul>
                    {review.issue_codes.map((code) => (
                      <li key={code}>
                        {formatLabel(code)}
                      </li>
                    ))}
                  </ul>
                </div>
              )
            )}

            <label className="cq-consent">
              <input
                type="checkbox"
                checked={consent}
                disabled={matchingMutation.isPending}
                onChange={(event) =>
                  setConsent(event.target.checked)
                }
              />

              <span>
                I understand the remaining uncertainty
                and want to calculate or view a provisional
                compatibility report.
              </span>
            </label>
          </div>
        </div>
      )}

      <div className="cq-actions">
        <button
          type="button"
          className="cq-primary-button"
          disabled={
            !canProceed ||
            busy ||
            !cacheKey
          }
          onClick={() => matchingMutation.mutate()}
        >
          <Target size={17} />

          {matchingMutation.isPending
            ? "Calculating compatibility..."
            : status.has_saved_result
              ? "Check compatibility"
              : "Calculate compatibility"}
        </button>

        {status.has_saved_result && (
          <span className="cq-muted">
            <Database size={15} />
            Saved report available
          </span>
        )}
      </div>

      {busy && (
        <p className="cq-muted" role="status">
          {matchingMutation.isPending
            ? "Evaluating qualifications and saving the report..."
            : "Checking current matching information..."}
        </p>
      )}

      {matchingMutation.isError && (
        <div className="cq-error" role="alert">
          {getErrorMessage(matchingMutation.error)}
        </div>
      )}

      {savedReport.isError && canProceed && (
        <div className="cq-error" role="alert">
          {getErrorMessage(savedReport.error)}
        </div>
      )}

      {currentReport && (
        <MatchingReport result={currentReport} />
      )}
    </>
  );
}


// ================================================
// MAIN COMPATIBILITY PANEL
// ================================================

export default function MatchingReadinessPanel({
  jobId,
}) {
  const id = Number(jobId);

  const analysisRunning = useIsMutating({
    mutationKey: ["job-analysis", id],
    exact: true,
  }) > 0;

  const statusQuery = useQuery({
    queryKey: [
      "matching-readiness",
      id,
      "authorization",
    ],

    queryFn: ({ signal }) =>
      getMatchingStatus(id, signal),

    enabled:
      Number.isInteger(id) &&
      id > 0 &&
      !analysisRunning,

    retry: false,

    staleTime: 0,

    refetchOnMount: "always",

    refetchOnWindowFocus: true,
  });

  const status = statusQuery.data;

  return (
    <section className="cq-panel">

      <div className="cq-header">
        <div>
          <h2>
            <Target size={23} />
            Job compatibility
          </h2>

          <p>
            Compare your active resume with this
            job's documented qualifications.
          </p>
        </div>

        <button
          type="button"
          className="cq-refresh-button"
          disabled={
            statusQuery.isFetching ||
            analysisRunning
          }
          onClick={() => statusQuery.refetch()}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      {analysisRunning ? (
        <p className="cq-muted">
          Job analysis is running. Matching will be
          available after the current profile is checked.
        </p>
      ) : statusQuery.isPending ? (
        <p className="cq-muted">
          Checking matching authorization...
        </p>
      ) : statusQuery.isError ? (
        <div className="cq-error" role="alert">
          {getErrorMessage(statusQuery.error)}
        </div>
      ) : !status?.allowed ? (
        <div className="cq-warning">
          <AlertCircle size={21} />

          <div>
            <strong>Matching unavailable</strong>

            <p>
              {status?.blocker?.message ||
                "Matching is not currently authorized."}
            </p>

            {status?.blocker?.code === "no_active_resume" && (
              <a href="/resumes">Select an active resume</a>
            )}
          </div>
        </div>
      ) : (
        <AuthorizedMatching
          key={status.expected_cache_key}
          jobId={id}
          status={status}
          checking={statusQuery.isFetching}
        />
      )}

    </section>
  );
}