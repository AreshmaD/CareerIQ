import { useState } from "react";

import {
  AlertTriangle,
  BarChart3,
  Info,
} from "lucide-react";

import QueryState from "../common/QueryState";

import {
  formatNumber,
  formatPercentage,
} from "../../utils/formatters";

const RATE_OPTIONS = [
  {
    value: "response_rate",
    label: "Response rate",
  },
  {
    value: "interview_rate",
    label: "Interview rate",
  },
  {
    value: "offer_rate",
    label: "Offer rate",
  },
  {
    value: "acceptance_rate",
    label: "Acceptance rate",
  },
];

export default function PerformanceComparison({
  title,
  description,
  groupLabel,
  query,
}) {
  const [metric, setMetric] = useState("interview_rate");
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("volume");

  const groups = query.data?.groups || [];

  const metricLabel = RATE_OPTIONS.find(
    (option) => option.value === metric
  )?.label;

  const filtered = groups
    .filter((group) =>
      group.name
        .toLowerCase()
        .includes(search.trim().toLowerCase())
    )
    .sort((a, b) => {
      if (sortBy === "rate") {
        return (
          (b[metric] ?? -1) - (a[metric] ?? -1) ||
          b.total_applications - a.total_applications ||
          a.name.localeCompare(b.name)
        );
      }

      return (
        b.total_applications - a.total_applications ||
        a.name.localeCompare(b.name)
      );
    });

  const chartGroups = filtered.slice(0, 8);

  return (
    <section className="panel performance-panel">
      <div className="panel-header">
        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>

        <BarChart3 size={22} />
      </div>

      <QueryState query={query}>
        <div className="analytics-controls">
          <label className="form-field">
            Search {groupLabel.toLowerCase()}

            <input
              value={search}
              placeholder={`Search ${groupLabel.toLowerCase()}...`}
              onChange={(event) =>
                setSearch(event.target.value)
              }
            />
          </label>

          <label className="form-field">
            Performance metric

            <select
              value={metric}
              onChange={(event) =>
                setMetric(event.target.value)
              }
            >
              {RATE_OPTIONS.map((option) => (
                <option
                  key={option.value}
                  value={option.value}
                >
                  {option.label}
                </option>
              ))}
            </select>
          </label>

          <label className="form-field">
            Sort by

            <select
              value={sortBy}
              onChange={(event) =>
                setSortBy(event.target.value)
              }
            >
              <option value="volume">
                Application volume
              </option>

              <option value="rate">
                Selected outcome rate
              </option>
            </select>
          </label>
        </div>

        {filtered.length === 0 ? (
          <div className="empty-state">
            <BarChart3 size={32} />

            <h3>No matching analytics data</h3>

            <p>
              Record more applications or change
              your search.
            </p>
          </div>
        ) : (
          <>
            <div className="performance-chart">
              <div className="performance-chart-heading">
                <h3>{metricLabel}</h3>

                <span>
                  Showing {chartGroups.length} of{" "}
                  {filtered.length} groups
                </span>
              </div>

              {chartGroups.map((group) => (
                <div
                  className="performance-chart-row"
                  key={group.company_id ?? group.name}
                >
                  <div className="performance-row-heading">
                    <div>
                      <strong>{group.name}</strong>

                      <span className="sample-count">
                        {" "}
                        (n = {group.total_applications})
                      </span>

                      {group.small_sample && (
                        <span
                          className="small-sample"
                          title="Fewer than five applications"
                        >
                          <AlertTriangle size={13} />
                          Small sample
                        </span>
                      )}
                    </div>

                    <strong>
                      {formatPercentage(group[metric])}
                    </strong>
                  </div>

                  <div
                    className="progress-track"
                    aria-hidden="true"
                  >
                    <div
                      className={`progress-fill performance-fill ${
                        group.small_sample ? "limited-sample" : ""
                      }`}
                      style={{
                        width: `${Math.min(
                          100,
                          Math.max(0, Number(group[metric]) || 0)
                        )}%`,
                      }}
                    />
                  </div>
                </div>
              ))}

              <div className="chart-axis">
                <span>0%</span>
                <span>25%</span>
                <span>50%</span>
                <span>75%</span>
                <span>100%</span>
              </div>
            </div>

            <div className="analytics-table-wrapper">
              <table className="analytics-table">
                <caption>
                  Historical outcomes by{" "}
                  {groupLabel.toLowerCase()}
                </caption>

                <thead>
                  <tr>
                    <th scope="col">{groupLabel}</th>
                    <th scope="col">Applications</th>
                    <th scope="col">Responses</th>
                    <th scope="col">Interviews</th>
                    <th scope="col">Offers</th>
                    <th scope="col">Accepted</th>
                    <th scope="col">{metricLabel}</th>
                    <th scope="col">Sample</th>
                  </tr>
                </thead>

                <tbody>
                  {filtered.map((group) => (
                    <tr key={group.company_id ?? group.name}>
                      <th scope="row">{group.name}</th>

                      <td>
                        {formatNumber(group.total_applications)}
                      </td>

                      <td>
                        {formatNumber(group.responded_applications)}
                      </td>

                      <td>
                        {formatNumber(group.interviewed_applications)}
                      </td>

                      <td>
                        {formatNumber(group.offered_applications)}
                      </td>

                      <td>
                        {formatNumber(group.accepted_applications)}
                      </td>

                      <td className="analytics-rate">
                        {formatPercentage(group[metric])}
                      </td>

                      <td>
                        {group.small_sample ? (
                          <span className="small-sample">
                            <AlertTriangle size={13} />
                            Limited
                          </span>
                        ) : (
                          <span className="sample-count">
                            5 or more
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <p className="chart-note">
              Showing {filtered.length} of {groups.length} groups.
              Rates use all applications within each group
              as the denominator.
            </p>
          </>
        )}

        <div className="analytics-note">
          <Info size={18} />

          <p>
            Groups with fewer than five applications
            have limited evidence. Observed differences
            do not establish statistical significance
            or causation.
          </p>
        </div>
      </QueryState>
    </section>
  );
}