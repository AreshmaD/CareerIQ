import {
  Link,
  useParams,
} from "react-router-dom";

import {
  ArrowLeft,
  ExternalLink,
  RefreshCw,
} from "lucide-react";

import PageHeader from "../components/common/PageHeader";
import QueryState from "../components/common/QueryState";

import ApplicationNotes
  from "../components/applications/ApplicationNotes";

import ApplicationTimeline
  from "../components/applications/ApplicationTimeline";

import ApplicationFollowUps
  from "../components/applications/ApplicationFollowUps";

import {
  useApplication,
} from "../hooks/useApplications";

import {
  STATUS_COLORS,
} from "../constants/applicationStatuses";

import {
  formatStatus,
  formatSalary,
  formatUtcDateTime,
  safeExternalUrl,
} from "../utils/formatters";

import "../styles/jobs.css";
import "../styles/applications.css";
import "../styles/applicationDetails.css";

export default function ApplicationDetails() {
  const { applicationId } = useParams();

  const validId =
    /^[1-9]\d*$/.test(applicationId || "") &&
    Number.isSafeInteger(Number(applicationId));

  const query = useApplication(
    validId ? applicationId : undefined
  );

  const application = query.data;

  const job = application?.job;

  const postingUrl = safeExternalUrl(job?.job_url);

  const statusColor =
    STATUS_COLORS[application?.status] || "#64748b";

  if (!validId) {
    return (
      <section className="panel empty-state">
        <h2>Invalid application ID</h2>

        <Link to="/applications" className="text-link">
          Back to applications
        </Link>
      </section>
    );
  }

  return (
    <div className="page">
      <Link
        to="/applications"
        className="text-link job-details-link"
      >
        <ArrowLeft size={16} />
        Back to applications
      </Link>

      <QueryState query={query}>
        {application && (
          <>
            <PageHeader
              title={job?.title || "Application details"}
              description={[
                job?.company?.name,
                job?.location,
              ].filter(Boolean).join(" · ")}
            >
              <button
                type="button"
                className="button button-secondary"
                disabled={query.isFetching}
                onClick={() => query.refetch()}
              >
                <RefreshCw
                  size={15}
                  className={query.isFetching ? "spin" : ""}
                />
                Refresh
              </button>

              {job?.id && (
                <Link
                  to={`/jobs/${job.id}`}
                  className="button button-secondary"
                >
                  View job
                </Link>
              )}

              {postingUrl && (
                <a
                  href={postingUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="button button-primary"
                >
                  Original posting
                  <ExternalLink size={15} />
                </a>
              )}
            </PageHeader>

            <div className="application-detail-status">
              <span
                className="application-status"
                style={{
                  color: statusColor,
                  backgroundColor: `${statusColor}16`,
                }}
              >
                {formatStatus(application.status)}
              </span>

              <span
                className={`priority-label ${application.priority}`}
              >
                {formatStatus(application.priority)} priority
              </span>
            </div>

            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2>Application details</h2>
                  <p>Recorded information about this opportunity.</p>
                </div>
              </div>

              <dl className="job-detail-grid">
                {[
                  [
                    "Applied on",
                    formatUtcDateTime(application.applied_at),
                  ],
                  [
                    "Last updated",
                    formatUtcDateTime(application.updated_at),
                  ],
                  ["Category", job?.category],
                  ["Work arrangement", formatStatus(job?.work_type)],
                  ["Employment type", job?.employment_type],
                  [
                    "Salary range",
                    formatSalary(
                      job?.salary_min,
                      job?.salary_max
                    ),
                  ],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd>{value || "Not specified"}</dd>
                  </div>
                ))}
              </dl>
            </section>

            <div className="application-detail-grid">
              <div className="application-detail-main">
                <ApplicationNotes
                  key={application.id}
                  application={application}
                />

                <ApplicationFollowUps
                  applicationId={application.id}
                />
              </div>

              <ApplicationTimeline
                applicationId={application.id}
              />
            </div>
          </>
        )}
      </QueryState>
    </div>
  );
}