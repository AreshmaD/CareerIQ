import { useState } from "react";

import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import {
  getEmails,
  getEmail,
  analyzeEmail,
  matchEmail,
  getEmailApprovals,
} from "../api/emails";

import EmailApprovalActions, {
  EmailProposalButton,
} from "../components/email/EmailApprovalActions";

import "./EmailsPage.css";


function formatLabel(value) {
  if (!value) return "Unknown";

  return String(value)
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}


function formatDate(value) {
  if (!value) return "Not available";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Not available";
  }

  return date.toLocaleString();
}


function ErrorMessage({ error }) {
  if (!error) return null;

  return (
    <div className="ei-error" role="alert">
      {error.message || "Something went wrong."}
    </div>
  );
}


function MetricCard({ label, value }) {
  return (
    <div className="ei-metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}


function EmailAnalysis({ intelligence }) {
  if (!intelligence?.result) {
    return (
      <div className="ei-empty">
        This email has not been analyzed yet.
      </div>
    );
  }

  const result = intelligence.result;
  const classification = result.classification || {};

  const fields = Object.entries(
    result.extraction || {}
  ).filter(([, field]) => field?.value);

  return (
    <section className="ei-section">

      <div className="ei-section-heading">
        <h3>AI Analysis</h3>

        <span className="ei-tag">
          {formatLabel(classification.category)}
        </span>
      </div>

      {classification.security_flag && (
        <div className="ei-error">
          Security warning: suspicious email content.
          Automated actions are blocked.
        </div>
      )}

      <p className="ei-description">
        {classification.explanation}
      </p>

      <h4>Extracted information</h4>

      {fields.length === 0 ? (
        <p className="ei-muted">
          No structured information available.
        </p>
      ) : (
        <div className="ei-fields">
          {fields.map(([name, field]) => (
            <div className="ei-field" key={name}>
              <span>{formatLabel(name)}</span>

              <strong>{field.value}</strong>

              <details>
                <summary>Source evidence</summary>

                <blockquote>
                  {field.quote}
                </blockquote>
              </details>
            </div>
          ))}
        </div>
      )}

      <h4>Classification evidence</h4>

      {(classification.evidence || []).map(
        (item, index) => (
          <blockquote
            className="ei-evidence"
            key={index}
          >
            {item.quote}

            <small>
              Source: {formatLabel(item.source)}
            </small>
          </blockquote>
        )
      )}

      <div className="ei-notice">
        Human review required.
        No application has been automatically updated.
      </div>

    </section>
  );
}


function ApplicationMatch({ result }) {
  if (!result) return null;

  return (
    <section className="ei-section">

      <h3>Application Match</h3>

      <span className="ei-tag">
        {formatLabel(result.status)}
      </span>

      {result.status === "security_blocked" && (
        <div className="ei-error">
          Matching blocked by security safeguards.
        </div>
      )}

      {result.status === "unique_match" && (
        <p className="ei-description">
          One matching application was identified.
          Review it before proposing any changes.
        </p>
      )}

      {(result.candidates || []).map((candidate) => (
        <div
          className="ei-candidate"
          key={candidate.application_id}
        >
          <strong>{candidate.company}</strong>

          <span>{candidate.job_title}</span>

          <small>
            Application #{candidate.application_id}
          </small>

          <div className="ei-match-flags">
            {candidate.company_match && (
              <span>Company matched</span>
            )}

            {candidate.job_title_match && (
              <span>Job title matched</span>
            )}
          </div>
        </div>
      ))}

      {!(result.candidates || []).length && (
        <p className="ei-muted">
          No eligible application candidates.
        </p>
      )}

    </section>
  );
}


function EmailDetail({ emailId }) {
  const queryClient = useQueryClient();
  const [matchResult, setMatchResult] = useState(null);

  const emailQuery = useQuery({
    queryKey: ["email", emailId],
    queryFn: () => getEmail(emailId),
    retry: false,
  });

  const analysisMutation = useMutation({
    mutationFn: () => analyzeEmail(emailId),

    onSuccess: async () => {
      setMatchResult(null);

      await queryClient.invalidateQueries({
        queryKey: ["email", emailId],
      });
    },
  });

  const matchMutation = useMutation({
    mutationFn: () => matchEmail(emailId),
    onMutate: () => setMatchResult(null),
    onSuccess: setMatchResult,
  });

  if (emailQuery.isPending) {
    return (
      <div className="ei-empty">
        Loading email...
      </div>
    );
  }

  if (emailQuery.isError) {
    return (
      <ErrorMessage error={emailQuery.error} />
    );
  }

  const email = emailQuery.data;

  const securityFlag =
    email.intelligence?.result?.classification
      ?.security_flag === true;

  return (
    <div className="ei-detail">

      <section className="ei-section">

        <span className="ei-muted">
          {formatDate(email.received_at)}
        </span>

        <h2>{email.subject}</h2>

        <p className="ei-muted">
          From: {email.sender}
        </p>

        <div className="ei-message">
          {email.body}
        </div>

        <div className="ei-actions">

          <button
            className="ei-primary"
            disabled={
              analysisMutation.isPending ||
              matchMutation.isPending
            }
            onClick={() => analysisMutation.mutate()}
          >
            {analysisMutation.isPending
              ? "Analyzing email..."
              : email.intelligence
                ? "Refresh analysis"
                : "Analyze email"}
          </button>

          <button
            className="ei-secondary"
            disabled={
              !email.intelligence ||
              securityFlag ||
              analysisMutation.isPending ||
              matchMutation.isPending
            }
            onClick={() => matchMutation.mutate()}
          >
            {matchMutation.isPending
              ? "Finding match..."
              : "Find application match"}
          </button>

        </div>

        {analysisMutation.isPending && (
          <p className="ei-muted" role="status">
            Local AI is analyzing and verifying
            the email content.
          </p>
        )}

        <ErrorMessage
          error={analysisMutation.error}
        />

        <ErrorMessage
          error={matchMutation.error}
        />

      </section>

      <EmailAnalysis
        intelligence={email.intelligence}
      />

      <ApplicationMatch result={matchResult} />

      <EmailProposalButton
        emailId={emailId}
        matchResult={matchResult}
        intelligence={email.intelligence}
      />

    </div>
  );
}


function ApprovalQueue({ approvals }) {
  return (
    <section className="ei-section">

      <div className="ei-section-heading">
        <h3>Approval Queue</h3>

        <span className="ei-tag">
          {approvals.length} proposals
        </span>
      </div>

      {approvals.length === 0 ? (
        <p className="ei-muted">
          No email action proposals yet.
        </p>
      ) : (
        <div className="ei-approvals">

          {approvals.map((approval) => (
            <div
              key={approval.id}
              className="ei-candidate"
            >
              <div className="ei-section-heading">

                <strong>
                  {approval.proposal?.company}
                </strong>

                <span className="ei-tag">
                  {formatLabel(approval.status)}
                </span>

              </div>

              <span>
                {approval.proposal?.job_title}
              </span>

              <small>
                {formatLabel(
                  approval.proposal?.proposed_intent
                )}
              </small>

              <small>
                Created: {formatDate(approval.created_at)}
              </small>

              <EmailApprovalActions
                key={`${approval.id}-${approval.status}`}
                approval={approval}
              />
            </div>
          ))}

        </div>
      )}

    </section>
  );
}


export default function EmailsPage() {
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState(null);
  const [tab, setTab] = useState("inbox");

  const emailsQuery = useQuery({
    queryKey: ["emails"],
    queryFn: getEmails,
    retry: false,
  });

  const approvalsQuery = useQuery({
    queryKey: ["email-approvals"],
    queryFn: getEmailApprovals,
    retry: false,
  });

  const emails = emailsQuery.data?.items || [];

  const approvals = Array.isArray(approvalsQuery.data)
    ? approvalsQuery.data
    : [];

  const pending = approvals.filter(
    (approval) => approval.status === "pending"
  ).length;

  const filteredEmails = emails.filter((email) => {
    const content =
      `${email.sender} ${email.subject}`.toLowerCase();

    return content.includes(
      search.trim().toLowerCase()
    );
  });

  const activeEmailId =
    filteredEmails.find(
      (email) => email.id === selectedId
    )?.id ??
    filteredEmails[0]?.id ??
    null;

  return (
    <main className="ei-page">

      <header className="ei-header">

        <div>
          <h1>Email Intelligence</h1>

          <p>
            Understand recruitment emails and
            manage your next steps.
          </p>
        </div>

        <span className="ei-demo">
          Synthetic demo
        </span>

      </header>

      <div className="ei-metrics">

        <MetricCard
          label="Imported emails (loaded)"
          value={
            emailsQuery.isSuccess
              ? emails.length
              : "—"
          }
        />

        <MetricCard
          label="Approval proposals"
          value={
            approvalsQuery.isSuccess
              ? approvals.length
              : "—"
          }
        />

        <MetricCard
          label="Pending reviews"
          value={
            approvalsQuery.isSuccess
              ? pending
              : "—"
          }
        />

      </div>

      <div className="ei-tabs">

        <button
          className={tab === "inbox" ? "active" : ""}
          onClick={() => setTab("inbox")}
        >
          Inbox
        </button>

        <button
          className={tab === "approvals" ? "active" : ""}
          onClick={() => setTab("approvals")}
        >
          Approval Queue
        </button>

      </div>

      <ErrorMessage error={emailsQuery.error} />

      <ErrorMessage error={approvalsQuery.error} />

      {tab === "inbox" ? (

        <div className="ei-workspace">

          <aside className="ei-inbox">

            <div className="ei-inbox-header">

              <h3>Recruitment Inbox</h3>

              <input
                type="search"
                aria-label="Search emails"
                placeholder="Search emails..."
                value={search}
                onChange={(event) =>
                  setSearch(event.target.value)
                }
              />

              <small>
                {filteredEmails.length} emails
              </small>

            </div>

            {emailsQuery.isPending && (
              <div className="ei-empty">
                Loading inbox...
              </div>
            )}

            {filteredEmails.map((email) => (
              <button
                key={email.id}
                className={
                  `ei-email-item ${
                    activeEmailId === email.id
                      ? "selected"
                      : ""
                  }`
                }
                onClick={() => setSelectedId(email.id)}
              >

                <strong>{email.subject}</strong>

                <span>{email.sender}</span>

                <small>
                  {formatDate(email.received_at)}
                </small>

              </button>
            ))}

            {emailsQuery.isSuccess &&
              !filteredEmails.length && (
                <div className="ei-empty">
                  No matching emails.
                </div>
              )}

          </aside>

          {activeEmailId ? (
            <EmailDetail
              key={activeEmailId}
              emailId={activeEmailId}
            />
          ) : (
            <div className="ei-empty">
              Select an email to view its details.
            </div>
          )}

        </div>

      ) : approvalsQuery.isPending ? (
        <div className="ei-empty">
          Loading approval queue...
        </div>
      ) : approvalsQuery.isSuccess ? (
        <ApprovalQueue approvals={approvals} />
      ) : null}

    </main>
  );
}
