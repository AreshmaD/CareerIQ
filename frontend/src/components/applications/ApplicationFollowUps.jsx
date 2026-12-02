import {
  CalendarClock,
  CheckCircle,
} from "lucide-react";

import QueryState from "../common/QueryState";

import { Link } from "react-router-dom";

import {
  useApplicationFollowUps,
} from "../../hooks/useFollowUps";

import {
  formatUtcDateTime,
} from "../../utils/formatters";

export default function ApplicationFollowUps({
  applicationId,
}) {
  const query = useApplicationFollowUps(applicationId);

  const followUps = query.data || [];

  const pendingCount = followUps.filter(
    (item) => !item.completed
  ).length;

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Follow-up reminders</h2>
          <p>Tasks associated with this application.</p>
        </div>

        <div className="followup-header-actions">
            {query.data && (
                <span className="data-updated">
                {pendingCount} pending
                </span>
            )}

            <Link
                to={`/follow-ups?applicationId=${applicationId}`}
                className="button button-secondary"
            >
                Add reminder
            </Link>
            </div>
      </div>

      <QueryState query={query}>
        {followUps.length === 0 ? (
          <div className="empty-state">
            <CalendarClock size={32} />
            <h3>No follow-up reminders</h3>
            <p>No tasks have been recorded for this application.</p>
          </div>
        ) : (
          <div className="detail-followup-list">
            {followUps.map((item) => (
              <article
                className="detail-followup"
                key={item.id}
              >
                <div className="followup-icon">
                  {item.completed ? (
                    <CheckCircle size={21} />
                  ) : (
                    <CalendarClock size={21} />
                  )}
                </div>

                <div className="detail-followup-content">
                  <h3>{item.task}</h3>

                  <p>
                    Due: {formatUtcDateTime(item.due_at)}
                  </p>

                  {item.notes && <p>{item.notes}</p>}

                  {item.completed && item.completed_at && (
                    <p>
                      Completed:{" "}
                      {formatUtcDateTime(item.completed_at)}
                    </p>
                  )}
                </div>

                <span
                  className={`followup-status ${
                    item.completed ? "completed" : "pending"
                  }`}
                >
                  {item.completed ? "Completed" : "Pending"}
                </span>
              </article>
            ))}
          </div>
        )}
      </QueryState>
    </section>
  );
}