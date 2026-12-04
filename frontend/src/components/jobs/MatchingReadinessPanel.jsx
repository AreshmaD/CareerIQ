import { Link } from "react-router-dom";

import {
  useQuery,
  useIsMutating,
} from "@tanstack/react-query";

import {
  FileText,
  Briefcase,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  Lock,
} from "lucide-react";

import {
  getMatchingReadiness,
} from "../../api/jobIntelligence";

import "./MatchingReadinessPanel.css";


const STATUS_LABELS = {
  verified: "Verified",
  missing: "Not analyzed",
  stale: "Refresh required",
  review_required: "Review required",
  blocked: "Blocked",
};


const BLOCKER_MESSAGES = {
  no_active_resume:
    "Select an active resume from My Resumes.",

  resume_missing:
    "Extract and analyze your active resume.",

  resume_stale:
    "Refresh or reanalyze your active resume.",

  resume_review_required:
    "Your resume profile requires human review.",

  resume_blocked:
    "Check the restrictions on your resume profile.",

  job_missing:
    "Analyze this job description.",

  job_stale:
    "Reanalyze the outdated job profile.",

  job_review_required:
    "The job profile requires human review.",

  job_blocked:
    "Check the restrictions on this job profile.",
};


function getErrorMessage(error) {
  const detail = error?.response?.data?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  return (
    detail?.message ||
    error?.message ||
    "Unable to retrieve matching readiness."
  );
}


// ================================================
// INDIVIDUAL PROFILE STATUS CARD
// ================================================

function ProfileStatusCard({
  title,
  subtitle,
  icon,
  readiness,
}) {
  const status = readiness?.status ?? "missing";

  const statusLabel = readiness
    ? STATUS_LABELS[status] || "Unknown status"
    : "Not selected";

  return (
    <article className="mr-profile-card">
      <div className="mr-profile-icon">
        {icon}
      </div>

      <h3>{title}</h3>

      <p className="mr-muted">
        {subtitle}
      </p>

      <span
        className={`mr-status mr-status-${status}`}
      >
        {statusLabel}
      </span>

      {readiness?.reason && (
        <p className="mr-reason">
          {readiness.reason.replaceAll("_", " ")}
        </p>
      )}
    </article>
  );
}


// ================================================
// MATCHING BLOCKERS
// ================================================

function MatchingBlockers({ blockers }) {
  if (blockers.length === 0) {
    return null;
  }

  return (
    <div className="mr-warning">
      <div className="mr-result-heading">
        <AlertCircle size={21} />

        <strong>
          Action required before matching
        </strong>
      </div>

      <ul>
        {blockers.map((blocker) => (
          <li key={blocker}>
            {BLOCKER_MESSAGES[blocker] ||
              blocker.replaceAll("_", " ")}
          </li>
        ))}
      </ul>
    </div>
  );
}


// ================================================
// MAIN MATCHING READINESS PANEL
// ================================================

export default function MatchingReadinessPanel({
  jobId,
}) {
  const normalizedJobId = Number(jobId);

  const validJobId =
    Number.isSafeInteger(normalizedJobId) &&
    normalizedJobId > 0;

  const analysisRunning = useIsMutating({
    mutationKey: [
      "job-analysis",
      normalizedJobId,
    ],
    exact: true,
  }) > 0;

  const query = useQuery({
    queryKey: [
      "matching-readiness",
      normalizedJobId,
    ],

    queryFn: () =>
      getMatchingReadiness(normalizedJobId),

    enabled: validJobId && !analysisRunning,

    retry: false,

    staleTime: 0,
  });

  const readiness = query.data;

  if (!validJobId) {
    return null;
  }

  const isChecking =
    analysisRunning ||
    query.isPending ||
    query.isFetching;

  return (
    <section className="mr-panel">
      <header className="mr-header">
        <div>
          <p className="mr-eyebrow">
            CAREER INTELLIGENCE
          </p>

          <h2>Job Matching Readiness</h2>

          <p className="mr-muted">
            Check whether your active resume
            and this job are ready for
            compatibility analysis.
          </p>
        </div>

        <button
          type="button"
          className="mr-button mr-button-secondary"
          disabled={isChecking}
          onClick={() => query.refetch()}
        >
          <RefreshCw size={15} />

          Refresh status
        </button>
      </header>

      {/* Loading state */}

      {isChecking && (
        <div className="mr-loading" role="status">
          {analysisRunning
            ? "Job analysis is running..."
            : "Checking matching readiness..."}
        </div>
      )}

      {/* Error state */}

      {!isChecking && query.isError && (
        <div className="mr-error" role="alert">
          {getErrorMessage(query.error)}
        </div>
      )}

      {/* Profile readiness results */}

      {!isChecking &&
        query.isSuccess &&
        readiness && (
          <>
            <div className="mr-profile-grid">
              <ProfileStatusCard
                title="Active resume"
                subtitle={
                  readiness.active_resume_id !== null
                    ? `Resume #${readiness.active_resume_id}`
                    : "No active resume selected"
                }
                icon={<FileText size={24} />}
                readiness={
                  readiness.resume_readiness
                }
              />

              <ProfileStatusCard
                title="Job profile"
                subtitle={`Job #${normalizedJobId}`}
                icon={<Briefcase size={24} />}
                readiness={
                  readiness.job_readiness
                }
              />
            </div>

            {/* Both profiles are verified */}

            {readiness.profiles_ready && (
              <div className="mr-success">
                <div className="mr-result-heading">
                  <CheckCircle2 size={23} />

                  <strong>
                    Both profiles are ready
                  </strong>
                </div>

                <p>
                  Your active resume and this job
                  satisfy their current
                  verification checks.
                </p>

                <p>
                  Compatibility scoring will become
                  available in the next development
                  phase.
                </p>
              </div>
            )}

            {/* One or more profiles are not ready */}

            {!readiness.profiles_ready && (
              <MatchingBlockers
                blockers={readiness.blockers ?? []}
              />
            )}

            {/* Navigation and future matching */}

            <div className="mr-actions">
              <Link
                to="/resumes"
                className="mr-button mr-button-secondary"
              >
                <FileText size={16} />

                Manage resumes
              </Link>

              <button
                type="button"
                className="mr-button"
                disabled
              >
                <Lock size={16} />

                Calculate compatibility
              </button>
            </div>
          </>
        )}

      <p className="mr-safety-note">
        Profile readiness does not authorize
        automatic matching. Compatibility
        scoring is not enabled yet.
      </p>
    </section>
  );
}