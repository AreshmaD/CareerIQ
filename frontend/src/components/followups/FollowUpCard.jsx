import { Link } from "react-router-dom";

import {
  CalendarClock,
  CheckCircle,
  Pencil,
  RotateCcw,
} from "lucide-react";

import {
  useUpdateFollowUp,
  useFollowUpWritePending,
} from "../../hooks/useFollowUps";

import {
  formatUtcDateTime,
} from "../../utils/formatters";

import {
  getReminderUrgency,
} from "../../utils/followUpDates";

import { getApiErrorMessage } from "../../utils/apiError";

const urgencyLabels = {
  overdue: "Overdue",
  today: "Due today",
  upcoming: "Upcoming",
  completed: "Completed",
  unknown: "Unknown",
};

export default function FollowUpCard({
  reminder,
  application,
  onEdit,
}) {
  const mutation = useUpdateFollowUp();
  const writePending = useFollowUpWritePending();

  const urgency = getReminderUrgency(reminder);

  function toggleCompleted() {
    if (writePending) return;

    mutation.mutate({
      id: reminder.id,

      payload: {
        completed: !reminder.completed,
      },
    });
  }

  return (
    <article
      className={`reminder-card ${urgency}`}
    >
      <div className="reminder-heading">
        <div className={`reminder-icon ${urgency}`}>
          {reminder.completed ? (
            <CheckCircle size={22} />
          ) : (
            <CalendarClock size={22} />
          )}
        </div>

        <div className="reminder-title">
          <h3>{reminder.task}</h3>

          <Link
            to={`/applications/${reminder.application_id}`}
            className="text-link"
          >
            {application
              ? `${application.job?.title || "Application"} · ${application.job?.company?.name || "Unknown company"}`
              : `Application #${reminder.application_id}`}
          </Link>
        </div>

        <span className={`reminder-badge ${urgency}`}>
          {urgencyLabels[urgency]}
        </span>
      </div>

      <div className="reminder-dates">
        <p>
          Due: {formatUtcDateTime(reminder.due_at)}
        </p>

        {reminder.completed && reminder.completed_at && (
          <p>
            Completed:{" "}
            {formatUtcDateTime(reminder.completed_at)}
          </p>
        )}
      </div>

      {reminder.notes && (
        <p className="application-notes">
          {reminder.notes}
        </p>
      )}

      {mutation.isError && (
        <p className="form-error" role="alert">
          {getApiErrorMessage(mutation.error)}
        </p>
      )}

      <div className="reminder-actions">
        <button
          type="button"
          className="button button-secondary"
          disabled={writePending}
          onClick={() => onEdit(reminder)}
        >
          <Pencil size={15} />
          Edit
        </button>

        <button
          type="button"
          className={`button ${
            reminder.completed
              ? "button-secondary"
              : "button-primary"
          }`}
          disabled={writePending}
          onClick={toggleCompleted}
        >
          {reminder.completed ? (
            <RotateCcw size={15} />
          ) : (
            <CheckCircle size={15} />
          )}

          {mutation.isPending
            ? "Saving..."
            : reminder.completed
              ? "Reopen"
              : "Mark complete"}
        </button>
      </div>
    </article>
  );
}