import { useParams } from "react-router-dom";

import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import {
  analyzeJob,
  getJobProfile,
  getJobReadiness,
} from "../../api/jobIntelligence";

import "./JobIntelligencePanel.css";


const STATUS_LABELS = {
  missing: "Not analyzed",
  stale: "Refresh required",
  review_required: "Review required",
  verified: "Verified",
  blocked: "Blocked",
};


const RELATIONSHIP_LABELS = {
  single: "Individual skill",
  all_of: "All skills required within this group",
  any_of: "Any one of these skills",
  unspecified: "Relationship unspecified",
};


// ================================================
// UTILITY FUNCTIONS
// ================================================

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    return detail
      .map((item) => item.msg)
      .filter(Boolean)
      .join("; ");
  }

  if (
    error?.code === "ECONNABORTED" ||
    error?.code === "ETIMEDOUT"
  ) {
    return (
      "Analysis timed out. Processing may still " +
      "be running. Refresh before trying again."
    );
  }

  return (
    detail?.message ||
    error?.message ||
    "Something went wrong."
  );
}


function formatExperience(minimum, maximum) {
  if (minimum !== null && minimum !== undefined) {
    if (maximum !== null && maximum !== undefined) {
      if (minimum === maximum) {
        return `${minimum} year(s)`;
      }

      return `${minimum}–${maximum} years`;
    }

    return `At least ${minimum} year(s)`;
  }

  if (maximum !== null && maximum !== undefined) {
    return `Up to ${maximum} year(s)`;
  }

  return "Duration not specified";
}


// ================================================
// SUPPORTING EVIDENCE
// ================================================

function Evidence({ evidence }) {
  const items = Array.isArray(evidence)
    ? evidence
    : evidence
      ? [evidence]
      : [];

  if (items.length === 0) {
    return null;
  }

  return (
    <details className="ji-evidence">
      <summary>View supporting evidence</summary>

      <div className="ji-evidence-content">
        {items.map((item, index) => (
          <blockquote key={index}>
            {typeof item === "string"
              ? item
              : JSON.stringify(item)}
          </blockquote>
        ))}
      </div>
    </details>
  );
}


// ================================================
// SKILL REQUIREMENT GROUP
// ================================================

function SkillGroup({ requirement }) {
  const skills = requirement.skills ?? [];

  return (
    <article className="ji-requirement-card">
      <div className="ji-skills">
        {skills.map((skill, index) => (
          <span
            key={index}
            className={`ji-skill ji-skill-${
              requirement.level
            }`}
          >
            {skill}
          </span>
        ))}
      </div>

      <p className="ji-muted">
        {RELATIONSHIP_LABELS[
          requirement.relationship
        ] || "Relationship unspecified"}
      </p>

      <Evidence
        evidence={requirement.evidence}
      />
    </article>
  );
}


function SkillRequirements({
  requirements = [],
}) {
  const groups = [
    {
      level: "required",
      title: "Required skills",
    },
    {
      level: "preferred",
      title: "Preferred skills",
    },
    {
      level: "unspecified",
      title: "Unspecified skill requirements",
    },
  ];

  return (
    <div className="ji-section-stack">
      {groups.map(({ level, title }) => {
        const items = requirements.filter(
          (item) => item.level === level
        );

        return (
          <section
            key={level}
            className="ji-section"
          >
            <h3>{title}</h3>

            {items.length === 0 ? (
              <p className="ji-muted">
                No verified requirements
                in this category.
              </p>
            ) : (
              <div className="ji-record-list">
                {items.map((item, index) => (
                  <SkillGroup
                    key={index}
                    requirement={item}
                  />
                ))}
              </div>
            )}
          </section>
        );
      })}
    </div>
  );
}


// ================================================
// EXPERIENCE REQUIREMENTS
// ================================================

function ExperienceRequirements({
  requirements = [],
}) {
  return (
    <section className="ji-section">
      <h3>Experience requirements</h3>

      {requirements.length === 0 ? (
        <p className="ji-muted">
          No verified experience requirements.
        </p>
      ) : (
        <div className="ji-record-list">
          {requirements.map((item, index) => (
            <article
              className="ji-requirement-card"
              key={index}
            >
              <div className="ji-card-heading">
                <strong>
                  {formatExperience(
                    item.minimum_years,
                    item.maximum_years
                  )}
                </strong>

                <span className="ji-level">
                  {item.level}
                </span>
              </div>

              <p>{item.description}</p>

              <Evidence
                evidence={item.evidence}
              />
            </article>
          ))}
        </div>
      )}
    </section>
  );
}


// ================================================
// EDUCATION REQUIREMENTS
// ================================================

function EducationRequirements({
  requirements = [],
}) {
  return (
    <section className="ji-section">
      <h3>Education requirements</h3>

      {requirements.length === 0 ? (
        <p className="ji-muted">
          No verified education requirements.
        </p>
      ) : (
        <div className="ji-record-list">
          {requirements.map((item, index) => (
            <article
              className="ji-requirement-card"
              key={index}
            >
              <div className="ji-card-heading">
                <strong>
                  {item.degree ||
                    "Education qualification"}
                </strong>

                <span className="ji-level">
                  {item.level}
                </span>
              </div>

              {item.field_of_study && (
                <p className="ji-muted">
                  {item.field_of_study}
                </p>
              )}

              <p>{item.description}</p>

              {item.accepts_equivalent_experience ===
                true && (
                <p className="ji-muted">
                  Equivalent experience accepted.
                </p>
              )}

              {item.accepts_equivalent_experience ===
                false && (
                <p className="ji-muted">
                  Equivalent experience not accepted.
                </p>
              )}

              <Evidence
                evidence={item.evidence}
              />
            </article>
          ))}
        </div>
      )}
    </section>
  );
}


// ================================================
// CERTIFICATIONS AND OTHER QUALIFICATIONS
// ================================================

function AdditionalQualifications({
  title,
  requirements = [],
}) {
  return (
    <section className="ji-section">
      <h3>{title}</h3>

      {requirements.length === 0 ? (
        <p className="ji-muted">
          No verified requirements.
        </p>
      ) : (
        <div className="ji-record-list">
          {requirements.map((item, index) => (
            <article
              key={index}
              className="ji-requirement-card"
            >
              <div className="ji-card-heading">
                <strong>
                  {item.name ||
                    item.description ||
                    "Qualification"}
                </strong>

                <span className="ji-level">
                  {item.level}
                </span>
              </div>

              {item.issuer && (
                <p>{item.issuer}</p>
              )}

              <Evidence
                evidence={item.evidence}
              />
            </article>
          ))}
        </div>
      )}
    </section>
  );
}


// ================================================
// VERIFICATION REPORT
// ================================================

function VerificationReport({
  verification,
  status,
}) {
  const issues = Array.isArray(
    verification?.issues
  )
    ? verification.issues
    : [];

  const repairs = Array.isArray(
    verification?.repairs
  )
    ? verification.repairs
    : [];

  return (
    <section className="ji-section">
      <h3>Verification report</h3>

      {status === "review_required" ? (
        <div className="ji-warning">
          Human review is required. Some
          qualifications may be incomplete
          or ambiguous.
        </div>
      ) : (
        <div className="ji-success">
          This profile satisfies the current
          verification checks.
        </div>
      )}

      {verification ? (
        <>
          <div className="ji-verification-grid">
            <div>
              <span>Items checked</span>
              <strong>
                {verification.checked_items ?? "—"}
              </strong>
            </div>

            <div>
              <span>Items retained</span>
              <strong>
                {verification.retained_items ?? "—"}
              </strong>
            </div>

            <div>
              <span>Issues</span>
              <strong>{issues.length}</strong>
            </div>

            <div>
              <span>Repairs</span>
              <strong>{repairs.length}</strong>
            </div>
          </div>

          {issues.length > 0 && (
            <details className="ji-report">
              <summary>Verification issues</summary>

              {issues.map((issue, index) => (
                <div
                  className="ji-notice"
                  key={index}
                >
                  <strong>{issue.code}</strong>
                  <p>{issue.message}</p>
                </div>
              ))}
            </details>
          )}

          {repairs.length > 0 && (
            <details className="ji-report">
              <summary>Verification repairs</summary>

              {repairs.map((repair, index) => (
                <div
                  className="ji-notice"
                  key={index}
                >
                  <strong>{repair.code}</strong>
                  <p>{repair.message}</p>
                </div>
              ))}
            </details>
          )}
        </>
      ) : (
        <p className="ji-muted">
          Detailed verification information
          is unavailable.
        </p>
      )}

      <p className="ji-muted">
        Verification does not guarantee complete
        extraction. Automatic matching remains
        disabled.
      </p>
    </section>
  );
}


// ================================================
// STRUCTURED JOB PROFILE
// ================================================

function JobProfile({ profile }) {
  return (
    <div className="ji-section-stack">
      {profile.summary?.value && (
        <section className="ji-section">
          <h3>Job summary</h3>

          <p>{profile.summary.value}</p>

          <Evidence
            evidence={profile.summary.evidence}
          />
        </section>
      )}

      <SkillRequirements
        requirements={
          profile.skill_requirements ?? []
        }
      />

      <ExperienceRequirements
        requirements={
          profile.experience_requirements ?? []
        }
      />

      <EducationRequirements
        requirements={
          profile.education_requirements ?? []
        }
      />

      <AdditionalQualifications
        title="Certifications"
        requirements={
          profile.certification_requirements ?? []
        }
      />

      <AdditionalQualifications
        title="Other qualifications"
        requirements={
          profile.other_qualifications ?? []
        }
      />

      <section className="ji-section">
        <h3>Responsibilities</h3>

        {(profile.responsibilities ?? []).length === 0 ? (
          <p className="ji-muted">
            No verified responsibilities.
          </p>
        ) : (
          <div className="ji-record-list">
            {profile.responsibilities.map(
              (item, index) => (
                <article
                  key={index}
                  className="ji-requirement-card"
                >
                  <p>{item.value}</p>

                  <Evidence
                    evidence={item.evidence}
                  />
                </article>
              )
            )}
          </div>
        )}
      </section>
    </div>
  );
}


// ================================================
// MAIN JOB INTELLIGENCE PANEL
// ================================================

export default function JobIntelligencePanel() {
  const { jobId: routeJobId } = useParams();

  const jobId = Number(routeJobId);

  const validJobId =
    Number.isSafeInteger(jobId) && jobId > 0;

  const queryClient = useQueryClient();

  const readinessQuery = useQuery({
    queryKey: ["job-readiness", jobId],

    queryFn: () =>
      getJobReadiness(jobId),

    enabled: validJobId,

    retry: false,
  });

  const analysisMutation = useMutation({
    mutationKey: ["job-analysis", jobId],

    mutationFn: (force) =>
        analyzeJob(jobId, force),

    retry: false,

    onSettled: async () => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["job-readiness", jobId],
        }),

        queryClient.invalidateQueries({
          queryKey: ["job-profile", jobId],
        }),

        queryClient.invalidateQueries({
          queryKey: ["matching-readiness"],
        }),
      ]);
    },
  });

  const status =
    readinessQuery.data?.status;

  const hasCurrentProfile =
    readinessQuery.isSuccess &&
    (
      status === "verified" ||
      status === "review_required"
    );

  const profileQuery = useQuery({
    queryKey: ["job-profile", jobId],

    queryFn: () =>
      getJobProfile(jobId),

    enabled:
      validJobId &&
      hasCurrentProfile &&
      !analysisMutation.isPending,

    retry: false,

    staleTime: 0,
  });

  const response = profileQuery.data;

  const profile =
    response?.profile ??
    response?.profile_json;

  const verification =
    response?.verification ??
    response?.verification_json;

  function handleRefresh() {
    readinessQuery.refetch();

    queryClient.invalidateQueries({
      queryKey: ["job-profile", jobId],
    });

    queryClient.invalidateQueries({
      queryKey: ["matching-readiness"],
    });
  }

  if (!validJobId) {
    return null;
  }

  return (
    <section className="ji-panel">
      <header className="ji-header">
        <div>
          <p className="ji-eyebrow">
            AI INTELLIGENCE
          </p>

          <h2>Job Description Intelligence</h2>

          <p className="ji-muted">
            Understand the skills, experience and
            qualifications required for this role.
          </p>
        </div>

        {readinessQuery.isSuccess && (
          <span
            className={`ji-status ji-status-${status}`}
          >
            {STATUS_LABELS[status] ||
              "Unknown status"}
          </span>
        )}
      </header>

      <div className="ji-actions">
        <button
          type="button"
          className="ji-button"
          disabled={
            analysisMutation.isPending ||
            readinessQuery.isFetching ||
            readinessQuery.isError
          }
          onClick={() =>
            analysisMutation.mutate(
              hasCurrentProfile
            )
          }
        >
          {analysisMutation.isPending
            ? "Analyzing..."
            : hasCurrentProfile
              ? "Reanalyze job"
              : "Analyze job description"}
        </button>

        <button
          type="button"
          className="ji-button ji-button-secondary"
          disabled={
            analysisMutation.isPending ||
            readinessQuery.isFetching ||
            profileQuery.isFetching
          }
          onClick={handleRefresh}
        >
          Refresh status
        </button>
      </div>

      {analysisMutation.isPending && (
        <div className="ji-processing" role="status">
          <span className="ji-spinner" />

          Analyzing and verifying job qualifications...
        </div>
      )}

      {analysisMutation.isError && (
        <div className="ji-error" role="alert">
          {getErrorMessage(
            analysisMutation.error
          )}
        </div>
      )}

      {readinessQuery.isError && (
        <div className="ji-error" role="alert">
          {getErrorMessage(
            readinessQuery.error
          )}
        </div>
      )}

      {readinessQuery.isFetching &&
        !analysisMutation.isPending && (
          <p className="ji-muted">
            Checking profile readiness...
          </p>
        )}

      {!hasCurrentProfile &&
        readinessQuery.isSuccess &&
        !analysisMutation.isPending && (
          <div className="ji-empty">
            {status === "stale"
              ? "The saved profile is outdated. Analyze the job again."
              : status === "blocked"
                ? "The profile is blocked. Check its readiness reason."
                : "Analyze this job description to view structured qualifications."}

            {readinessQuery.data?.reason && (
              <p className="ji-muted">
                Reason: {readinessQuery.data.reason}
              </p>
            )}
          </div>
        )}

      {hasCurrentProfile &&
        !analysisMutation.isPending && (
          <>
            {profileQuery.isFetching && (
              <p className="ji-muted">
                Loading structured job profile...
              </p>
            )}

            {profileQuery.isError &&
              !profileQuery.isFetching && (
                <div className="ji-error" role="alert">
                  {getErrorMessage(
                    profileQuery.error
                  )}
                </div>
              )}

            {profileQuery.isSuccess &&
              !profileQuery.isFetching &&
              !readinessQuery.isFetching && (
                <>
                  {profile &&
                  typeof profile === "object" &&
                  !Array.isArray(profile) ? (
                    <>
                      <JobProfile
                        profile={profile}
                      />

                      <VerificationReport
                        verification={verification}
                        status={status}
                      />
                    </>
                  ) : (
                    <div
                      className="ji-error"
                      role="alert"
                    >
                      Unexpected job profile format.
                    </div>
                  )}
                </>
              )}
          </>
        )}
    </section>
  );
}