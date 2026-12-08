import { useState } from "react";

import {
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import { Link } from "react-router-dom";

import {
  createEmailProposal,
  decideEmailProposal,
  previewEmailAction,
  executeEmailAction,
  getEmailFollowUp,
} from "../../api/emails";


const SUPPORTED_CATEGORIES = new Set([
  "application_confirmation",
  "interview_invitation",
  "assessment_invitation",
  "rejection",
  "offer",
  "withdrawal_confirmation",
]);


function formatLabel(value) {
  return String(value || "Unknown")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}


function ActionError({ error }) {
  if (!error) return null;

  return (
    <div className="ei-error" role="alert">
      {error.message || "Action failed."}
    </div>
  );
}


export function EmailProposalButton({
  emailId,
  matchResult,
  intelligence,
}) {
  const queryClient = useQueryClient();

  const classification =
    intelligence?.result?.classification;

  const eligible =
    matchResult?.status === "unique_match" &&
    classification?.security_flag === false &&
    SUPPORTED_CATEGORIES.has(
      classification?.category
    );

  const mutation = useMutation({
    mutationFn: () => createEmailProposal(emailId),

    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: ["email-approvals"],
      }),
  });

  if (!eligible) return null;

  return (
    <section className="ei-section">

      <h3>Propose Application Update</h3>

      <p className="ei-muted">
        Create a proposal for your review.
        This will not update the application.
      </p>

      <button
        className="ei-primary"
        disabled={
          mutation.isPending ||
          mutation.isSuccess
        }
        onClick={() => mutation.mutate()}
      >
        {mutation.isPending
          ? "Creating proposal..."
          : mutation.isSuccess
            ? "Proposal available"
            : "Create approval proposal"}
      </button>

      {mutation.isSuccess && (
        <div className="ei-success" role="status">
          Proposal #{mutation.data.id} is available.
          Open the Approval Queue to review it.
          Current status:{" "}
          {formatLabel(mutation.data.status)}.
        </div>
      )}

      <ActionError error={mutation.error} />

    </section>
  );
}


export default function EmailApprovalActions({
  approval,
}) {
  const queryClient = useQueryClient();

  const [note, setNote] = useState("");
  const [preview, setPreview] = useState(null);
  const [confirmed, setConfirmed] = useState(false);
  const [execution, setExecution] = useState(null);
  const [followUp, setFollowUp] = useState(null);

  const decisionMutation = useMutation({
    mutationFn: (decision) =>
      decideEmailProposal(approval.id, {
        decision,
        expected_proposal_key: approval.proposal_key,
        note: note.trim() || null,
      }),

    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: ["email-approvals"],
      }),
  });

  const previewMutation = useMutation({
    mutationFn: () =>
      previewEmailAction(approval.id),

    onMutate: () => {
      setPreview(null);
      setConfirmed(false);
    },

    onSuccess: setPreview,
  });

  const executionMutation = useMutation({
    mutationFn: (executionKey) =>
      executeEmailAction(
        approval.id,
        executionKey
      ),

    onSuccess: async (result) => {
      setExecution(result);
      setPreview(null);
      setConfirmed(false);

      await queryClient.invalidateQueries();
    },

    onError: () => {
      setPreview(null);
      setConfirmed(false);
    },
  });

  const followUpMutation = useMutation({
    mutationFn: () =>
      getEmailFollowUp(approval.id),

    onMutate: () => setFollowUp(null),

    onSuccess: setFollowUp,
  });

  const busy =
    decisionMutation.isPending ||
    previewMutation.isPending ||
    executionMutation.isPending ||
    followUpMutation.isPending;

  return (
    <div className="ei-approval-actions">

      <details className="ei-review-evidence">

        <summary>Review supporting evidence</summary>

        {(approval.proposal?.evidence || []).map(
          (item, index) => (
            <blockquote key={index}>
              {item.quote}
            </blockquote>
          )
        )}

      </details>

      {approval.decision_note && (
        <p className="ei-muted">
          Review note: {approval.decision_note}
        </p>
      )}

      {approval.status === "pending" && (

        <div className="ei-review-form">

          <label htmlFor={`note-${approval.id}`}>
            Review note (optional)
          </label>

          <textarea
            id={`note-${approval.id}`}
            rows={3}
            maxLength={1000}
            placeholder="Add a review note..."
            value={note}
            disabled={busy}
            onChange={(event) =>
              setNote(event.target.value)
            }
          />

          <div className="ei-actions">

            <button
              className="ei-primary"
              disabled={busy || decisionMutation.isSuccess}
              onClick={() =>
                decisionMutation.mutate("approved")
              }
            >
              Approve
            </button>

            <button
              className="ei-danger"
              disabled={busy || decisionMutation.isSuccess}
              onClick={() =>
                decisionMutation.mutate("rejected")
              }
            >
              Reject
            </button>

          </div>

        </div>
      )}

      {approval.status === "rejected" && (
        <div className="ei-notice">
          This proposal was rejected.
          No application update is authorized.
        </div>
      )}

      {approval.status === "approved" && (

        <>

          <div className="ei-notice">
            Proposal approved.
            Approval alone does not change
            the application status.
          </div>

          <div className="ei-actions">

            <button
              className="ei-secondary"
              disabled={busy || Boolean(execution)}
              onClick={() =>
                previewMutation.mutate()
              }
            >
              {previewMutation.isPending
                ? "Validating..."
                : "Preview status update"}
            </button>

            <button
              className="ei-secondary"
              disabled={busy}
              onClick={() =>
                followUpMutation.mutate()
              }
            >
              {followUpMutation.isPending
                ? "Checking..."
                : "Suggest follow-up"}
            </button>

          </div>

        </>

      )}

      {preview && (

        <div className="ei-transition-panel">

          <h4>Validated Status Transition</h4>

          <div className="ei-transition">

            <div>
              <small>Current status</small>

              <strong>
                {formatLabel(preview.current_status)}
              </strong>
            </div>

            <span aria-hidden="true">→</span>

            <div>
              <small>Proposed status</small>

              <strong>
                {formatLabel(preview.target_status)}
              </strong>
            </div>

          </div>

          {!preview.execution_enabled ? (

            <div className="ei-notice">
              {preview.current_status ===
              preview.target_status
                ? "The application already has this status."
                : "Status execution is currently disabled."}
            </div>

          ) : (

            <>

              <label className="ei-confirmation">

                <input
                  type="checkbox"
                  checked={confirmed}
                  disabled={busy}
                  onChange={(event) =>
                    setConfirmed(event.target.checked)
                  }
                />

                I confirm this exact application
                status change.

              </label>

              <button
                className="ei-primary"
                disabled={
                  !confirmed ||
                  busy ||
                  !preview.transition_validated
                }
                onClick={() =>
                  executionMutation.mutate(
                    preview.execution_key
                  )
                }
              >
                {executionMutation.isPending
                  ? "Updating application..."
                  : "Confirm and update application"}
              </button>

            </>

          )}

        </div>

      )}

      {execution && (

        <div className="ei-success" role="status">

          <strong>
            Application update recorded.
          </strong>

          <p>
            {formatLabel(execution.previous_status)}
            {" → "}
            {formatLabel(execution.new_status)}
          </p>

          <small>
            Execution #{execution.id}
            {" · "}
            History event #{execution.application_event_id}
          </small>

          <p>
            <Link
              to={`/applications/${execution.application_id}`}
            >
              View application
            </Link>
          </p>

        </div>

      )}

      {followUp?.status === "recommendation_available" && (

        <div className="ei-follow-up-panel">

          <h4>Recommended Follow-up</h4>

          <span className="ei-tag">
            {formatLabel(followUp.priority)} priority
          </span>

          <p>
            <strong>{followUp.action}</strong>
          </p>

          <p>
            Suggested date:{" "}
            {followUp.suggested_due_date ||
              "Manual date required"}
          </p>

          {followUp.deadline_text && (
            <p>
              Original deadline:{" "}
              {followUp.deadline_text}
            </p>
          )}

          {followUp.estimated_deadline && (
            <p>
              Estimated deadline:{" "}
              {followUp.estimated_deadline}
            </p>
          )}

          {followUp.suggested_date_in_past && (
            <div className="ei-error">
              The suggested date has passed.
              Review and select a new date.
            </div>
          )}

          <p className="ei-muted">
            Verify the date before saving a reminder.
            No follow-up has been created automatically.
          </p>

          <Link
            to="/follow-ups"
            className="text-link"
          >
            Open Follow-ups
          </Link>

        </div>

      )}

      {followUp?.status === "not_required" && (
        <div className="ei-notice">
          No follow-up is recommended.
          {followUp.reason && ` ${followUp.reason}`}
        </div>
      )}

      <ActionError error={decisionMutation.error} />

      <ActionError error={previewMutation.error} />

      <ActionError error={executionMutation.error} />

      <ActionError error={followUpMutation.error} />

    </div>
  );
}
