import {
  useQuery,
  useQueries,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import {
  getResumes,
  getActiveResume,
  setActiveResume,
  clearActiveResume,
  getResumeReadiness,
} from "../api/resumeManagement";

import {
  ResumeUpload,
  ResumeProcessingActions,
} from "../components/resumes/ResumeWorkflow";

import "./ResumesPage.css";

import ResumeProfileView from "../components/resumes/ResumeProfileView";

const STATUS_LABELS = {
  missing: "Not analyzed",
  stale: "Refresh required",
  review_required: "Review required",
  verified: "Verified",
  blocked: "Blocked",
};


// ================================================
// UTILITY FUNCTIONS
// ================================================

function formatFileSize(bytes) {
  if (!Number.isFinite(bytes)) {
    return "Unknown size";
  }

  if (bytes < 1024) {
    return `${bytes} B`;
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}


function formatDate(value) {
  if (!value) {
    return "Unknown date";
  }

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Unknown date";
  }

  return date.toLocaleDateString();
}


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

  return (
    detail?.message ||
    error?.message ||
    "Something went wrong."
  );
}


// ================================================
// RESUME CARD
// ================================================

function ResumeCard({
  resume,
  readinessQuery,
  isActive,
  selectionDisabled,
  onSelect,
}) {
  const readiness = readinessQuery.data;

  const status = readiness?.status;

  const statusLabel =
    STATUS_LABELS[status] || "Unknown status";

  return (
    <article
      className={`resume-card ${
        isActive ? "resume-card-active" : ""
      }`}
    >
      {/* Resume document information */}

      <div className="resume-card-header">
        <div className="resume-file-icon">
          {resume.extension
            ?.replace(".", "")
            .toUpperCase() || "FILE"}
        </div>

        <div className="resume-file-info">
          <h3>
            {resume.original_filename ||
              resume.filename ||
              `Resume ${resume.id}`}
          </h3>

          <p>
            {formatFileSize(resume.size_bytes)}
          </p>
        </div>

        {isActive && (
          <span className="resume-active-badge">
            Active
          </span>
        )}
      </div>

      {/* Resume metadata and profile readiness */}

      <div className="resume-card-details">
        <div>
          <span className="resume-detail-label">
            Uploaded
          </span>

          <strong>
            {formatDate(resume.created_at)}
          </strong>
        </div>

        <div>
          <span className="resume-detail-label">
            Profile status
          </span>

          {readinessQuery.isPending ? (
            <span>Checking...</span>
          ) : readinessQuery.isError ? (
            <span className="resume-error-text">
              Unable to check status
            </span>
          ) : (
            <span
              className={`resume-status resume-status-${status}`}
            >
              {statusLabel}
            </span>
          )}
        </div>
      </div>

      {/* Text extraction and AI analysis */}

      <ResumeProcessingActions
        resumeId={resume.id}
        />

        <ResumeProfileView
        resumeId={resume.id}
        readinessQuery={readinessQuery}
        />
        
      {/* Active resume selection */}

      <div className="resume-card-actions">
        <button
          type="button"
          className="resume-button"
          disabled={
            isActive || selectionDisabled
          }
          onClick={() => onSelect(resume.id)}
        >
          {isActive
            ? "Active resume"
            : "Set active"}
        </button>
      </div>
    </article>
  );
}


// ================================================
// MAIN RESUME MANAGEMENT PAGE
// ================================================

export default function ResumesPage() {
  const queryClient = useQueryClient();

  // 1. Retrieve uploaded resume documents.

  const resumesQuery = useQuery({
    queryKey: ["resumes"],
    queryFn: getResumes,
  });

  // 2. Retrieve persistent active selection.

  const activeResumeQuery = useQuery({
    queryKey: ["active-resume"],
    queryFn: getActiveResume,
  });

  const resumes = resumesQuery.data ?? [];

  const activeResumeId =
    activeResumeQuery.data?.resume_id ?? null;

  // 3. Retrieve readiness for each resume.

  const readinessQueries = useQueries({
    queries: resumes.map((resume) => ({
      queryKey: [
        "resume-readiness",
        resume.id,
      ],

      queryFn: () =>
        getResumeReadiness(resume.id),
    })),
  });

  // 4. Change the active selection.

  const selectMutation = useMutation({
    mutationFn: setActiveResume,

    onSuccess: async (data) => {
      queryClient.setQueryData(
        ["active-resume"],
        data
      );

      await queryClient.invalidateQueries({
        queryKey: ["active-resume"],
      });

      await queryClient.invalidateQueries({
        queryKey: ["matching-readiness"],
      });
    },
  });

  // 5. Clear the active selection.

  const clearMutation = useMutation({
    mutationFn: clearActiveResume,

    onSuccess: async (data) => {
      queryClient.setQueryData(
        ["active-resume"],
        data
      );

      await queryClient.invalidateQueries({
        queryKey: ["active-resume"],
      });

      await queryClient.invalidateQueries({
        queryKey: ["matching-readiness"],
      });
    },
  });

  // 6. Prevent conflicting selection operations.

  const selectionDisabled =
    selectMutation.isPending ||
    clearMutation.isPending ||
    activeResumeQuery.isPending ||
    activeResumeQuery.isError;

  const mutationError =
    selectMutation.error ||
    clearMutation.error;

  // 7. Selection event handlers.

  function handleSelect(resumeId) {
    clearMutation.reset();

    selectMutation.mutate(resumeId);
  }

  function handleClear() {
    selectMutation.reset();

    clearMutation.mutate();
  }

  // 8. Calculate profile statistics.

  const verifiedCount = readinessQueries.filter(
    (query) =>
      query.isSuccess &&
      query.data?.status === "verified"
  ).length;

  const reviewCount = readinessQueries.filter(
    (query) =>
      query.isSuccess &&
      query.data?.status === "review_required"
  ).length;

  // 9. Refresh resume documents and profile statuses.

  function handleRefresh() {
    resumesQuery.refetch();

    activeResumeQuery.refetch();

    queryClient.invalidateQueries({
      queryKey: ["resume-readiness"],
    });

    queryClient.invalidateQueries({
      queryKey: ["resume-extraction"],
    });

    queryClient.invalidateQueries({
      queryKey: ["resume-profile"],
    });

    queryClient.invalidateQueries({
      queryKey: ["matching-readiness"],
    });
  }

  return (
    <main className="resumes-page">

      {/* ========================================
          PAGE HEADER
      ======================================== */}

      <header className="resumes-page-header">
        <div>
          <p className="resume-eyebrow">
            CAREER INTELLIGENCE
          </p>

          <h1>My Resumes</h1>

          <p className="resume-description">
            Manage your resume versions and
            professional profiles.
          </p>
        </div>
      </header>


      {/* ========================================
          RESUME UPLOAD
      ======================================== */}

      <ResumeUpload />


      {/* ========================================
          SUMMARY STATISTICS
      ======================================== */}

      <section className="resume-summary-grid">
        <div className="resume-summary-card">
          <span>Total resumes</span>

          <strong>
            {resumesQuery.isSuccess
              ? resumes.length
              : "—"}
          </strong>
        </div>

        <div className="resume-summary-card">
          <span>Active resumes</span>

          <strong>
            {activeResumeQuery.isSuccess
              ? activeResumeId !== null
                ? 1
                : 0
              : "—"}
          </strong>
        </div>

        <div className="resume-summary-card">
          <span>Verified profiles</span>

          <strong>
            {resumesQuery.isSuccess &&
            readinessQueries.every(
              (query) => query.isSuccess
            )
              ? verifiedCount
              : "—"}
          </strong>
        </div>

        <div className="resume-summary-card">
          <span>Needs review</span>

          <strong>
            {resumesQuery.isSuccess &&
            readinessQueries.every(
              (query) => query.isSuccess
            )
              ? reviewCount
              : "—"}
          </strong>
        </div>
      </section>


      {/* ========================================
          ACTIVE RESUME SELECTION
      ======================================== */}

      <section className="resume-selection-panel">
        <div>
          <h2>Active resume selection</h2>

          <p>
            Your active resume will be used for
            future job compatibility scoring.
          </p>
        </div>

        <button
          type="button"
          className="resume-button resume-button-secondary"
          disabled={
            activeResumeId === null ||
            selectionDisabled
          }
          onClick={handleClear}
        >
          {clearMutation.isPending
            ? "Clearing..."
            : "Clear selection"}
        </button>
      </section>


      {/* ========================================
          ERROR MESSAGES
      ======================================== */}

      {activeResumeQuery.isError && (
        <div
          className="resume-alert"
          role="alert"
        >
          {getErrorMessage(
            activeResumeQuery.error
          )}
        </div>
      )}

      {mutationError && (
        <div
          className="resume-alert"
          role="alert"
        >
          {getErrorMessage(mutationError)}
        </div>
      )}


      {/* ========================================
          UPLOADED RESUMES
      ======================================== */}

      <section>
        <div className="resume-section-heading">
          <h2>Uploaded resumes</h2>

          <button
            type="button"
            className="resume-button resume-button-secondary"
            disabled={
              resumesQuery.isFetching ||
              activeResumeQuery.isFetching
            }
            onClick={handleRefresh}
          >
            {resumesQuery.isFetching ||
            activeResumeQuery.isFetching
              ? "Refreshing..."
              : "Refresh"}
          </button>
        </div>


        {/* Loading state */}

        {resumesQuery.isPending && (
          <div className="resume-empty-state">
            Loading resumes...
          </div>
        )}


        {/* Error state */}

        {resumesQuery.isError && (
          <div
            className="resume-alert"
            role="alert"
          >
            {getErrorMessage(
              resumesQuery.error
            )}
          </div>
        )}


        {/* Empty state */}

        {resumesQuery.isSuccess &&
          resumes.length === 0 && (
            <div className="resume-empty-state">
              <h3>No resumes uploaded</h3>

              <p>
                Upload your first PDF or DOCX
                resume using the upload section
                above.
              </p>

              <span>
                Once uploaded, you can extract
                its text and generate an AI
                professional profile.
              </span>
            </div>
          )}


        {/* Resume cards */}

        {resumesQuery.isSuccess &&
          resumes.length > 0 && (
            <div className="resume-card-grid">
              {resumes.map((resume, index) => (
                <ResumeCard
                  key={resume.id}
                  resume={resume}
                  readinessQuery={
                    readinessQueries[index]
                  }
                  isActive={
                    resume.id === activeResumeId
                  }
                  selectionDisabled={
                    selectionDisabled
                  }
                  onSelect={handleSelect}
                />
              ))}
            </div>
          )}
      </section>


      {/* ========================================
          SAFETY INFORMATION
      ======================================== */}

      <p className="resume-safety-note">
        Selecting a resume does not automatically
        authorize AI job matching. Profiles must
        satisfy verification requirements first.
      </p>

    </main>
  );
}