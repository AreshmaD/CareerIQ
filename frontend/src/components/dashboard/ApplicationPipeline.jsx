import { usePipeline } from "../../hooks/useAnalytics";

import QueryState from "../common/QueryState";

import {
  formatNumber,
  formatStatus,
} from "../../utils/formatters";

const statusColors = {
  applied: "#64748b",
  screening: "#2563eb",
  assessment: "#7c3aed",
  interview: "#d97706",
  offer: "#0d9488",
  accepted: "#16a34a",
  declined: "#94a3b8",
  rejected: "#dc2626",
  withdrawn: "#a1a1aa",
  closed: "#475569",
};

export default function ApplicationPipeline() {
  const query = usePipeline();
  const { data } = query;

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Application pipeline</h2>
          <p>Current status of your applications.</p>
        </div>
      </div>

      <QueryState query={query}>
        {data && (
          <div className="pipeline-list">
            {data.stages.map((stage) => (
              <div
                className="pipeline-row"
                key={stage.status}
              >
                <div className="pipeline-label">
                  <span
                    className="status-dot"
                    style={{
                      backgroundColor:
                        statusColors[stage.status] ||
                        "#64748b",
                    }}
                  />

                  <span>
                    {formatStatus(stage.status)}
                  </span>
                </div>

                <div
                  className="progress-track"
                  aria-hidden="true"
                >
                  <div
                    className="progress-fill"
                    style={{
                      width: `${stage.percentage}%`,
                      backgroundColor:
                        statusColors[stage.status] ||
                        "#64748b",
                    }}
                  />
                </div>

                <strong className="pipeline-count">
                  {formatNumber(stage.count)}
                </strong>
              </div>
            ))}

            <div className="panel-footer">
              Total applications

              <strong>
                {formatNumber(data.total_applications)}
              </strong>
            </div>
          </div>
        )}
      </QueryState>
    </section>
  );
}