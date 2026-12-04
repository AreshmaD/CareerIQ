import { useState } from "react";

import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import {
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
} from "lucide-react";

import {
  getProfileReview,
  acknowledgeProfileReview,
} from "../../api/profileReview";

import {
  getResumeReadiness,
} from "../../api/resumeManagement";

import {
  getJobReadiness,
} from "../../api/jobIntelligence";

import "./ProfileReviewPanel.css";


function formatIssueCode(code) {
  if (!code) {
    return "Verification issue";
  }

  return code
    .replaceAll("_", " ")
    .replace(/^./, (char) => char.toUpperCase());
}


function getErrorMessage(error) {
  const detail = error?.response?.data?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  return (
    detail?.message ||
    error?.message ||
    "Unable to process the review."
  );
}


// ================================================
// VERIFICATION ISSUES
// ================================================

function VerificationIssues({ issues }) {
  if (!Array.isArray(issues) || !issues.length) {
    return (
      <p className="pr-muted">
        No individual issue details are available.
      </p>
    );
  }

  return (
    <div className="pr-issues">
      {issues.map((issue, index) => (
        <article
          className="pr-issue"
          key={`${issue.code}-${issue.path}-${index}`}
        >
          <div className="pr-issue-heading">
            <AlertTriangle size={17} />

            <strong>
              {formatIssueCode(issue.code)}
            </strong>
          </div>

          {issue.path && (
            <code className="pr-path">
              {issue.path}
            </code>
          )}

          {issue.message && (
            <p>{issue.message}</p>
          )}
        </article>
      ))}
    </div>
  );
}


// ================================================
// REVIEW FORM
// ================================================

function ReviewForm({
  profileType,
  sourceId,
  reviewData,
}) {
  const queryClient = useQueryClient();

  const [notes, setNotes] = useState("");

  const [acknowledged, setAcknowledged] =
    useState(false);

  const mutation = useMutation({
    mutationFn: () =>
      acknowledgeProfileReview(
        profileType,
        sourceId,
        {
          profile_fingerprint:
            reviewData.profile_fingerprint,

          acknowledged,

          notes: notes.trim() || null,
        }
      ),

    retry: false,

    onSettled: async () => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: [
            "profile-review",
            profileType,
            sourceId,
          ],
        }),

        queryClient.invalidateQueries({
          queryKey: [
            "profile-review-history",
            profileType,
            sourceId,
          ],
        }),

        queryClient.invalidateQueries({
          queryKey: ["matching-readiness"],
        }),
      ]);
    },
  });

  function handleSubmit(event) {
    event.preventDefault();

    if (
      !acknowledged ||
      notes.length > 1000 ||
      mutation.isPending
    ) {
      return;
    }

    mutation.mutate();
  }

  return (
    <form
      className="pr-form"
      onSubmit={handleSubmit}
    >
      <div className="pr-field">
        <label>
          Review notes (optional)

          <textarea
            value={notes}
            onChange={(event) =>
              setNotes(event.target.value)
            }
            placeholder="Record your observations..."
            maxLength={1000}
            rows={4}
            disabled={mutation.isPending}
          />
        </label>

        <span className="pr-character-count">
          {notes.length}/1000
        </span>
      </div>

      <label className="pr-checkbox">
        <input
          type="checkbox"
          checked={acknowledged}
          disabled={mutation.isPending}
          onChange={(event) =>
            setAcknowledged(event.target.checked)
          }
        />

        <span>
          I have inspected the source document
          and understand the unresolved
          verification issues.
        </span>
      </label>

      {mutation.isError && (
        <div className="pr-error" role="alert">
          {getErrorMessage(mutation.error)}
        </div>
      )}

      <button
        type="submit"
        className="pr-button"
        disabled={
          !acknowledged ||
          mutation.isPending
        }
      >
        <ShieldCheck size={17} />

        {mutation.isPending
          ? "Saving review..."
          : "Acknowledge review"}
      </button>
    </form>
  );
}


// ================================================
// SAVED REVIEW
// ================================================

function SavedReview({ review }) {
  const reviewedAt = review?.reviewed_at;

  const date = reviewedAt
    ? new Date(reviewedAt)
    : null;

  const formattedDate =
    date && !Number.isNaN(date.getTime())
      ? date.toLocaleString()
      : "Not available";

  return (
    <div className="pr-success">
      <div className="pr-issue-heading">
        <CheckCircle2 size={21} />

        <strong>
          Human review acknowledged
        </strong>
      </div>

      <p>
        Reviewed on: {formattedDate}
      </p>

      {review?.notes && (
        <>
          <strong>Review notes</strong>

          <p className="pr-saved-notes">
            {review.notes}
          </p>
        </>
      )}

      <p>
        The original verification report has
        been preserved.
      </p>
    </div>
  );
}


// ================================================
// MAIN REVIEW PANEL
// ================================================

export default function ProfileReviewPanel({
  profileType,
  sourceId,
}) {
  const normalizedId = Number(sourceId);

  const valid =
    Number.isSafeInteger(normalizedId) &&
    normalizedId > 0 &&
    ["resume", "job"].includes(profileType);

  const readinessQuery = useQuery({
    queryKey: [
      `${profileType}-readiness`,
      normalizedId,
    ],

    queryFn: () =>
      profileType === "resume"
        ? getResumeReadiness(normalizedId)
        : getJobReadiness(normalizedId),

    enabled: valid,

    retry: false,
  });

  const requiresReview =
    readinessQuery.data?.status ===
    "review_required";

  const reviewQuery = useQuery({
    queryKey: [
      "profile-review",
      profileType,
      normalizedId,
    ],

    queryFn: () =>
      getProfileReview(
        profileType,
        normalizedId
      ),

    enabled:
      valid &&
      requiresReview &&
      !readinessQuery.isFetching,

    retry: false,

    staleTime: 0,
  });

  if (!valid || !requiresReview) {
    return null;
  }

  const reviewData = reviewQuery.data;

  const isLoading =
    readinessQuery.isFetching ||
    reviewQuery.isPending ||
    reviewQuery.isFetching;

  return (
    <section className="pr-panel">
      <header className="pr-header">
        <div>
          <div className="pr-title">
            <ShieldCheck size={23} />

            <h3>Human Profile Review</h3>
          </div>

          <p className="pr-muted">
            Inspect the source information
            and acknowledge any unresolved
            verification issues.
          </p>
        </div>

        <button
          type="button"
          className="pr-refresh"
          disabled={isLoading}
          onClick={() => reviewQuery.refetch()}
        >
          <RefreshCw size={15} />

          Refresh
        </button>
      </header>

      {isLoading && (
        <p className="pr-muted" role="status">
          Loading review information...
        </p>
      )}

      {!isLoading && reviewQuery.isError && (
        <div className="pr-error" role="alert">
          {getErrorMessage(reviewQuery.error)}
        </div>
      )}

      {!isLoading &&
        reviewQuery.isSuccess &&
        reviewData && (
          <>
            <div className="pr-status-row">
              <span>
                Human review status
              </span>

              <span
                className={
                  reviewData.human_review_status
                    === "acknowledged"
                    ? "pr-status pr-status-reviewed"
                    : "pr-status"
                }
              >
                {formatIssueCode(
                  reviewData.human_review_status
                )}
              </span>
            </div>

            <VerificationIssues
              issues={reviewData.issues}
            />

            {reviewData.human_review_status
              === "pending" && (
                <ReviewForm
                  key={
                    reviewData.profile_fingerprint
                  }
                  profileType={profileType}
                  sourceId={normalizedId}
                  reviewData={reviewData}
                />
              )}

            {reviewData.human_review_status
              === "acknowledged" && (
                <SavedReview
                  review={reviewData.review}
                />
              )}
          </>
        )}

      <p className="pr-safety-note">
        Human acknowledgement does not change
        automated verification or authorize
        automatic matching.
      </p>
    </section>
  );
}