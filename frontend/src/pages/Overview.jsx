import { Link } from "react-router-dom";

import {
  BriefcaseBusiness,
  ClipboardList,
  Users,
  Award,
  ChartNoAxesCombined,
  CalendarClock,
  ArrowRight,
  RefreshCw,
  AlertCircle,
} from "lucide-react";

import PageHeader from "../components/common/PageHeader";

import { useOverview } from "../hooks/useAnalytics";
import { getApiErrorMessage } from "../utils/apiError";

const metrics = [
  {
    label: "Saved jobs",
    key: "total_jobs",
    icon: BriefcaseBusiness,
    caption: "All recorded opportunities",
  },
  {
    label: "Applications",
    key: "total_applications",
    icon: ClipboardList,
    caption: "Total submitted applications",
  },
  {
    label: "Interview rate",
    key: "interview_rate",
    icon: Users,
    caption: "Applications reaching interview",
    percentage: true,
  },
  {
    label: "Offers received",
    key: "offered_applications",
    icon: Award,
    caption: "Applications receiving offers",
  },
];

function formatMetric(value, percentage = false) {
  if (value === null || value === undefined) {
    return "—";
  }

  if (percentage) {
    return `${Number(value).toFixed(1)}%`;
  }

  return new Intl.NumberFormat("en-US").format(value);
}

export default function Overview() {
  const {
    data,
    isPending,
    isError,
    error,
    isFetching,
    refetch,
    dataUpdatedAt,
  } = useOverview();

  return (
    <div className="page">
      <PageHeader
        title="Career overview"
        description="Track your progress and make informed career decisions."
      >
        <button
          type="button"
          className="button button-secondary"
          disabled={isFetching}
          onClick={() => refetch()}
        >
          <RefreshCw
            size={16}
            className={isFetching ? "spin" : ""}
          />

          Refresh
        </button>

        <Link
          to="/jobs"
          className="button button-primary"
        >
          View jobs
          <ArrowRight size={16} />
        </Link>
      </PageHeader>

      {isError && (
        <div className="error-banner" role="alert">
          <AlertCircle size={21} />

          <div>
            <strong>
              {data
                ? "Unable to refresh dashboard"
                : "Unable to load dashboard"}
            </strong>

            <p>{getApiErrorMessage(error)}</p>

            {data && (
              <p>Displaying the last successfully loaded data.</p>
            )}
          </div>

          <button
            type="button"
            className="button button-secondary"
            disabled={isFetching}
            onClick={() => refetch()}
          >
            Try again
          </button>
        </div>
      )}

      <div className="metric-grid" aria-busy={isPending}>
        {metrics.map(
          ({
            label,
            key,
            icon: Icon,
            caption,
            percentage,
          }) => (
            <article
              className="metric-card"
              key={key}
            >
              <div className="metric-heading">
                <span>{label}</span>

                <div className="metric-icon">
                  <Icon size={20} />
                </div>
              </div>

              {isPending ? (
                <div
                  className="metric-skeleton"
                  aria-label="Loading metric"
                />
              ) : (
                <div className="metric-value">
                  {formatMetric(
                    data?.[key],
                    percentage
                  )}
                </div>
              )}

              <p className="metric-caption">
                {caption}
              </p>
            </article>
          )
        )}
      </div>

      {dataUpdatedAt > 0 && (
        <p className="data-updated" role="status">
          Last updated:{" "}
          {new Date(dataUpdatedAt).toLocaleString()}
          {isFetching && " · Refreshing..."}
        </p>
      )}

      <div className="dashboard-grid">
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2>Application activity</h2>
              <p>Monitor your application trends.</p>
            </div>
          </div>

          <div className="empty-state">
            <ChartNoAxesCombined size={32} />

            <h3>Application trends</h3>

            <p>
              Interactive weekly and monthly charts
              will be available in the next phase.
            </p>
          </div>
        </section>

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2>Today's actions</h2>
              <p>Important tasks and reminders.</p>
            </div>

            <Link
              to="/follow-ups"
              className="text-link"
            >
              View all
            </Link>
          </div>

          <div className="empty-state">
            <CalendarClock size={32} />

            <h3>Follow-up reminders</h3>

            <p>
              Your upcoming and overdue tasks
              will appear here in the next phase.
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}