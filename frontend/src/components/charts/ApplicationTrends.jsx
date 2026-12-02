import { useState } from "react";

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

import { useTrends } from "../../hooks/useAnalytics";

import QueryState from "../common/QueryState";

import {
  formatNumber,
  formatCalendarDate,
} from "../../utils/formatters";

export default function ApplicationTrends() {
  const [interval, setInterval] = useState("weekly");

  const query = useTrends({
    interval,
    periods: interval === "weekly" ? 12 : 6,
  });

  const { data } = query;

  function formatAxisDate(value) {
    return formatCalendarDate(
      value,
      interval === "monthly"
        ? { month: "short", day: undefined, year: "2-digit" }
        : { month: "short", day: "numeric" }
    );
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Application activity</h2>
          <p>Monitor your job search consistency.</p>
        </div>

        <div className="chart-toggle">
          {["weekly", "monthly"].map((value) => (
            <button
              key={value}
              type="button"
              aria-pressed={interval === value}
              className={
                interval === value ? "selected" : ""
              }
              onClick={() => setInterval(value)}
            >
              {value === "weekly"
                ? "Weekly"
                : "Monthly"}
            </button>
          ))}
        </div>
      </div>

      <QueryState query={query}>
        {data && (
          <>
            <div className="trend-summary">
              <div>
                <span>Total applications</span>
                <strong>
                  {formatNumber(data.total_applications)}
                </strong>
              </div>

              <div>
                <span>
                  Average per{" "}
                  {interval === "weekly"
                    ? "week"
                    : "month"}
                </span>

                <strong>
                  {formatNumber(data.average_applications)}
                </strong>
              </div>

              <div>
                <span>Most active period</span>
                <strong>
                  {data.peak_period
                    ? formatAxisDate(data.peak_period)
                    : "—"}
                </strong>
              </div>
            </div>

            <div className="activity-chart">
              <ResponsiveContainer
                width="100%"
                height="100%"
              >
                <AreaChart
                  data={data.points}
                  margin={{
                    top: 10,
                    right: 12,
                    bottom: 0,
                    left: -15,
                  }}
                >
                  <defs>
                    <linearGradient
                      id="applicationGradient"
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="1"
                    >
                      <stop
                        offset="5%"
                        stopColor="#0f766e"
                        stopOpacity={0.22}
                      />

                      <stop
                        offset="95%"
                        stopColor="#0f766e"
                        stopOpacity={0.01}
                      />
                    </linearGradient>
                  </defs>

                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="#e2e8f0"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="start_date"
                    tickFormatter={formatAxisDate}
                    tick={{ fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                    minTickGap={20}
                  />

                  <YAxis
                    allowDecimals={false}
                    tick={{ fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                  />

                  <Tooltip
                    labelFormatter={formatAxisDate}
                    contentStyle={{
                      borderRadius: 10,
                      border: "1px solid #e2e8f0",
                    }}
                  />

                  <Area
                    type="linear"
                    dataKey="applications"
                    name="Applications"
                    stroke="#0f766e"
                    strokeWidth={2.5}
                    fill="url(#applicationGradient)"
                    isAnimationActive={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            {data.total_applications === 0 && (
              <p className="chart-note">
                No applications recorded in this period.
              </p>
            )}

            <p className="chart-note">
              Current period may be incomplete.
              Calendar dates are based on UTC.
            </p>
          </>
        )}
      </QueryState>
    </section>
  );
}