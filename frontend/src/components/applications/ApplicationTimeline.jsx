import { History } from "lucide-react";

import QueryState from "../common/QueryState";

import {
  useApplicationEvents,
} from "../../hooks/useApplications";

import {
  STATUS_COLORS,
} from "../../constants/applicationStatuses";

import {
  formatStatus,
  formatUtcDateTime,
} from "../../utils/formatters";

export default function ApplicationTimeline({ applicationId }) {
  const query = useApplicationEvents(applicationId);

  // The backend returns chronological events.
  // Display the newest events first.
  const events = [...(query.data || [])].reverse();

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Application timeline</h2>
          <p>Complete history of hiring-stage changes.</p>
        </div>

        <History size={21} />
      </div>

      <QueryState query={query}>
        {events.length === 0 ? (
          <div className="empty-state">
            <History size={32} />
            <h3>No history recorded</h3>
          </div>
        ) : (
          <ol className="application-timeline">
            {events.map((event) => (
              <li
                className="timeline-event"
                key={event.id}
              >
                <span
                  className="timeline-dot"
                  style={{
                    backgroundColor:
                      STATUS_COLORS[event.new_status] ||
                      "#64748b",
                  }}
                />

                <div className="timeline-content">
                  <h3>
                    {event.old_status
                      ? formatStatus(event.new_status)
                      : "Application recorded"}
                  </h3>

                  <p className="timeline-date">
                    {formatUtcDateTime(event.event_at)}
                  </p>

                  <p className="timeline-transition">
                    {event.old_status
                      ? `${formatStatus(event.old_status)} → ${formatStatus(event.new_status)}`
                      : `Initial status: ${formatStatus(event.new_status)}`}
                  </p>

                  {event.notes && (
                    <p className="timeline-notes">
                      {event.notes}
                    </p>
                  )}

                  <span className="timeline-source">
                    Source: {formatStatus(event.source)}
                  </span>
                </div>
              </li>
            ))}
          </ol>
        )}
      </QueryState>
    </section>
  );
}