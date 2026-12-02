import { Link } from "react-router-dom";

import {
  Building2,
  CalendarDays,
  Flag,
} from "lucide-react";

import {
  useUpdateApplication,
  useApplicationWritePending,
} from "../../hooks/useApplications";

import {
  STATUS_COLORS,
  PRIORITIES,
  ACTIVE_STATUSES,
  getAllowedTransitions,
} from "../../constants/applicationStatuses";

import {
  formatStatus,
  formatUtcDateTime,
} from "../../utils/formatters";

import { getApiErrorMessage } from "../../utils/apiError";

export default function ApplicationCard({ application }) {
  const mutation = useUpdateApplication();
  const writePending = useApplicationWritePending();

  const job = application.job;

  const nextStatuses = getAllowedTransitions(
    application.status
  );

  const statusColor =
    STATUS_COLORS[application.status] || "#64748b";

  function updateField(field, value) {
    if (writePending) return;

    if (application[field] === value) return;

    if (field === "status") {
      if (!nextStatuses.includes(value)) {
        return;
      }

      if (!ACTIVE_STATUSES.includes(value)) {
        const confirmed = window.confirm(
          `Move this application to ` +
          `${formatStatus(value)}? ` +
          `This status cannot be reopened.`
        );

        if (!confirmed) return;
      }
    }

    mutation.mutate({
      id: application.id,

      payload: {
        [field]: value,
      },
    });
  }

  return (
    <article className="application-card">
      <div className="application-card-heading">
        <div className="job-company-icon">
          <Building2 size={21} />
        </div>

        <div className="application-title">
          <h2>
            <Link to={`/applications/${application.id}`}>
                {job?.title || "Unknown job"}
            </Link>
            </h2>
            <Link
                to={`/applications/${application.id}`}
                className="text-link"
            >
                View application details
            </Link>
          <p>
            {job?.company?.name || "Unknown company"}
          </p>
        </div>

        <span
          className="application-status"
          style={{
            color: statusColor,
            backgroundColor: `${statusColor}16`,
          }}
        >
          {formatStatus(application.status)}
        </span>
      </div>

      <div className="application-metadata">
        <span>
          <CalendarDays size={15} />

          Applied{" "}
          {formatUtcDateTime(application.applied_at)}
        </span>

        <span>
          <Flag size={15} />

          {formatStatus(application.priority)} priority
        </span>
      </div>

      <p className="application-resume">
        Resume:{" "}
        {application.resume_version || "Not specified"}
      </p>

      {application.notes && (
        <p className="application-notes">
          {application.notes}
        </p>
      )}

      <div className="application-controls">
        <label className="form-field">
          Status

          <select
            value={application.status}
            disabled={
              writePending ||
              nextStatuses.length === 0
            }
            onChange={(event) =>
              updateField("status", event.target.value)
            }
          >
            <option value={application.status}>
              {formatStatus(application.status)}
            </option>

            {nextStatuses.map((status) => (
              <option key={status} value={status}>
                {formatStatus(status)}
              </option>
            ))}
          </select>
        </label>

        <label className="form-field">
          Priority

          <select
            value={application.priority}
            disabled={writePending}
            onChange={(event) =>
              updateField("priority", event.target.value)
            }
          >
            {PRIORITIES.map((priority) => (
              <option key={priority} value={priority}>
                {formatStatus(priority)}
              </option>
            ))}
          </select>
        </label>
      </div>

      {mutation.isPending && (
        <p className="data-updated" role="status">
          Saving changes...
        </p>
      )}

      {mutation.isError && (
        <p className="form-error" role="alert">
          {getApiErrorMessage(mutation.error)}
        </p>
      )}

      {job?.id && (
        <Link
          to={`/jobs/${job.id}`}
          className="text-link"
        >
          View job details
        </Link>
      )}
    </article>
  );
}