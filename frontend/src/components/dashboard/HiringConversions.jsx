import { useConversions } from "../../hooks/useAnalytics";

import QueryState from "../common/QueryState";

import {
  formatNumber,
  formatPercentage,
} from "../../utils/formatters";

export default function HiringConversions() {
  const query = useConversions();
  const { data } = query;

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Hiring conversions</h2>

          <p>
            Historical outcomes across all applications.
          </p>
        </div>
      </div>

      <QueryState query={query}>
        {data && (
          <div className="conversion-list">
            {data.stages.map((stage) => (
              <div
                className="conversion-item"
                key={stage.stage}
              >
                <div className="conversion-heading">
                  <span>{stage.label}</span>

                  <strong>
                    {formatNumber(stage.count)}
                    {" · "}
                    {formatPercentage(stage.conversion_rate)}
                  </strong>
                </div>

                <div
                  className="progress-track"
                  aria-hidden="true"
                >
                  <div
                    className="progress-fill conversion-fill"
                    style={{
                      width: `${stage.conversion_rate}%`,
                    }}
                  />
                </div>
              </div>
            ))}

            <p className="chart-note">
              Rates are calculated using all submitted
              applications as the denominator.
              Hiring stages may be skipped.
            </p>
          </div>
        )}
      </QueryState>
    </section>
  );
}