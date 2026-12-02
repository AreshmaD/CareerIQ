import { useState } from "react";
import { Link } from "react-router-dom";

import {
  ClipboardPlus,
  CheckCircle,
} from "lucide-react";

import {
  useApplications,
  useCreateApplication,
} from "../../hooks/useApplications";

import { getApiErrorMessage } from "../../utils/apiError";

import { formatStatus } from "../../utils/formatters";

import "../../styles/jobs.css";
import "../../styles/applications.css";

export default function RecordApplication({ job }) {
  const [showForm, setShowForm] = useState(false);

  const applicationsQuery = useApplications();
  const mutation = useCreateApplication();

  const existingApplication =
    applicationsQuery.data?.find(
      (application) =>
        application.job_id === job.id ||
        application.job?.id === job.id
    ) || mutation.data;

  function handleSubmit(event) {
    event.preventDefault();

    const values = new FormData(event.currentTarget);

    const appliedAt = values.get("applied_at");

    const payload = {
      job_id: job.id,

      priority: values.get("priority"),

      resume_version:
        values.get("resume_version").trim() || null,

      notes:
        values.get("notes").trim() || null,
    };

    if (appliedAt) {
      payload.applied_at =
        new Date(appliedAt).toISOString();
    }

    mutation.mutate(payload, {
      onSuccess: () => setShowForm(false),
    });
  }

  if (existingApplication) {
    return (
      <section className="panel">
        <div className="recorded-application">
          <CheckCircle size={24} />

          <div>
            <h3>Application already recorded</h3>

            <p>
              Current status:{" "}
              {formatStatus(existingApplication.status)}
            </p>
          </div>

          <Link
            to={`/applications/${existingApplication.id}`}
            className="button button-secondary"
          >
            View applications
          </Link>
        </div>
      </section>
    );
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Track this opportunity</h2>

          <p>
            Record your application after applying
            through the employer's website.
          </p>
        </div>

        <button
          type="button"
          className="button button-primary"
          disabled={mutation.isPending}
          onClick={() =>
            setShowForm((value) => !value)
          }
        >
          <ClipboardPlus size={17} />

          {showForm ? "Close" : "Record application"}
        </button>
      </div>

      {showForm && (
        <form
          className="catalog-form"
          onSubmit={handleSubmit}
        >
          <div className="form-grid">
            <label className="form-field">
              Priority

              <select
                name="priority"
                defaultValue="medium"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </label>

            <label className="form-field">
              Resume version

              <input
                name="resume_version"
                placeholder="e.g. Data Analyst v2"
              />
            </label>

            <label className="form-field full-width">
              Application date and time

              <input
                type="datetime-local"
                name="applied_at"
              />

              <small>
                Uses your device's local timezone.
                Leave blank to use the current time.
              </small>
            </label>

            <label className="form-field full-width">
              Notes

              <textarea
                name="notes"
                rows={4}
                placeholder="Application details, recruiter information, etc."
              />
            </label>
          </div>

          {mutation.isError && (
            <p className="form-error" role="alert">
              {getApiErrorMessage(mutation.error)}
            </p>
          )}

          <div className="form-actions">
            <button
              type="button"
              className="button button-secondary"
              disabled={mutation.isPending}
              onClick={() => setShowForm(false)}
            >
              Cancel
            </button>

            <button
              type="submit"
              className="button button-primary"
              disabled={mutation.isPending}
            >
              {mutation.isPending
                ? "Recording..."
                : "Save application"}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}