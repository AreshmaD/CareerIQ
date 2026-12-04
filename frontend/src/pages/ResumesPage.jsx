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

import "./ResumesPage.css";


const STATUS_LABELS = {
  missing: "Not analyzed",
  stale: "Refresh required",
  review_required: "Review required",
  verified: "Verified",
  blocked: "Blocked",
};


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

  return (
    detail?.message ||
    error?.message ||
    "Something went wrong."
  );
}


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

      <div className="resume-card-actions">
        <button
          type="button"
          className="resume-button"
          disabled={
            isActive || selectionDisabled
          }
          onClick={() => onSelect(resume.id)}
        >
          {isActive ? "Active resume" : "Set active"}
        </button>
      </div>
    </article>
  );
}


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

  const selectionDisabled =
    selectMutation.isPending ||
    clearMutation.isPending ||
    activeResumeQuery.isPending ||
    activeResumeQuery.isError;

  const mutationError =
    selectMutation.error ||
    clearMutation.error;

  function handleSelect(resumeId) {
    clearMutation.reset();
    selectMutation.mutate(resumeId);
  }

  function handleClear() {
    selectMutation.reset();
    clearMutation.mutate();
  }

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

  return (
    <main className="resumes-page">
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

      {activeResumeQuery.isError && (
        <div className="resume-alert" role="alert">
          {getErrorMessage(activeResumeQuery.error)}
        </div>
      )}

      {mutationError && (
        <div className="resume-alert" role="alert">
          {getErrorMessage(mutationError)}
        </div>
      )}

      <section>
        <div className="resume-section-heading">
          <h2>Uploaded resumes</h2>

          <button
            type="button"
            className="resume-button resume-button-secondary"
            onClick={() => {
              resumesQuery.refetch();
              activeResumeQuery.refetch();

              queryClient.invalidateQueries({
                queryKey: ["resume-readiness"],
              });
            }}
          >
            Refresh
          </button>
        </div>

        {resumesQuery.isPending && (
          <div className="resume-empty-state">
            Loading resumes...
          </div>
        )}

        {resumesQuery.isError && (
          <div className="resume-alert" role="alert">
            {getErrorMessage(resumesQuery.error)}
          </div>
        )}

        {resumesQuery.isSuccess &&
          resumes.length === 0 && (
            <div className="resume-empty-state">
              <h3>No resumes uploaded</h3>

              <p>
                Upload your first resume to create
                a professional profile.
              </p>

              <span>
                Upload functionality is coming
                in the next development step.
              </span>
            </div>
          )}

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

      <p className="resume-safety-note">
        Selecting a resume does not automatically
        authorize AI job matching. Profiles must
        satisfy verification requirements first.
      </p>
    </main>
  );
}