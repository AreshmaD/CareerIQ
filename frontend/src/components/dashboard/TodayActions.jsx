import { Link } from "react-router-dom";

import {
  CalendarClock,
  AlertCircle,
  CalendarDays,
  CheckCircle,
} from "lucide-react";

import { useFollowUpWorkload } from "../../hooks/useAnalytics";

import QueryState from "../common/QueryState";

import {
  formatDateTime,
  formatNumber,
} from "../../utils/formatters";

const urgencyLabels = {
  overdue: "Overdue",
  today: "Due today",
  upcoming: "Upcoming",
};

export default function TodayActions() {
  const query = useFollowUpWorkload({
    timezone_name: "America/Chicago",
    limit: 5,
  });

  const { data } = query;

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Today's actions</h2>
          <p>Stay on top of your next steps.</p>
        </div>

        <Link
          to="/follow-ups"
          className="text-link"
        >
          View all
        </Link>
      </div>

      <QueryState query={query}>
        {data && (
          <>
            <div className="workload-grid">
              <div className="workload-item overdue">
                <AlertCircle size={17} />
                <span>Overdue</span>
                <strong>
                  {formatNumber(data.overdue)}
                </strong>
              </div>

              <div className="workload-item today">
                <CalendarClock size={17} />
                <span>Due today</span>
                <strong>
                  {formatNumber(data.due_today)}
                </strong>
              </div>

              <div className="workload-item upcoming">
                <CalendarDays size={17} />
                <span>Upcoming</span>
                <strong>
                  {formatNumber(data.upcoming)}
                </strong>
              </div>
            </div>

            {data.actions.length === 0 ? (
              <div className="empty-state">
                <CheckCircle size={32} />

                <h3>You're all caught up!</h3>

                <p>No pending follow-up reminders.</p>
              </div>
            ) : (
              <div className="action-list">
                {data.actions.map((action) => (
                  <article
                    className="action-row"
                    key={action.id}
                  >
                    <div
                      className={`action-icon ${action.urgency}`}
                    >
                      <CalendarClock size={19} />
                    </div>

                    <div className="action-details">
                      <h3>{action.task}</h3>

                      <p>
                        {action.job_title}
                        {" · "}
                        {action.company_name}
                      </p>

                      <span>
                        {formatDateTime(
                          action.due_at,
                          data.timezone
                        )}
                      </span>
                    </div>

                    <span
                      className={`urgency-label ${action.urgency}`}
                    >
                      {urgencyLabels[action.urgency]}
                    </span>
                  </article>
                ))}
              </div>
            )}

            {data.pending > data.actions.length && (
              <p className="chart-note">
                Showing {data.actions.length} of{" "}
                {data.pending} pending reminders.
              </p>
            )}
          </>
        )}
      </QueryState>
    </section>
  );
}