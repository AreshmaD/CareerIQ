import { Link } from "react-router-dom";

import {
  useQueryClient,
  useIsFetching,
} from "@tanstack/react-query";

import {
  BriefcaseBusiness,
  ClipboardList,
  Users,
  Award,
  ArrowRight,
  RefreshCw,
  AlertCircle,
} from "lucide-react";

import PageHeader from "../components/common/PageHeader";

import ApplicationTrends
  from "../components/charts/ApplicationTrends";

import ApplicationPipeline
  from "../components/dashboard/ApplicationPipeline";

import HiringConversions
  from "../components/dashboard/HiringConversions";

import TodayActions
  from "../components/dashboard/TodayActions";

import { useOverview } from "../hooks/useAnalytics";

import { getApiErrorMessage } from "../utils/apiError";

import {
  formatNumber,
  formatPercentage,
} from "../utils/formatters";

import "../styles/dashboard.css";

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

export default function Overview() {
  const queryClient = useQueryClient();

  const isFetching = useIsFetching({
    queryKey: ["analytics"],
  }) > 0;

  const {
    data,
    isPending,
    isError,
    error,
    dataUpdatedAt,
    refetch,
  } = useOverview();

  function refreshDashboard() {
    return queryClient.invalidateQueries({
      queryKey: ["analytics"],
    });
  }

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
          onClick={refreshDashboard}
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
                ? "Unable to refresh overview"
                : "Unable to load overview"}
            </strong>

            <p>{getApiErrorMessage(error)}</p>

            {data && (
              <p>Showing previously loaded data.</p>
            )}
          </div>

          <button
            type="button"
            className="button button-secondary"
            onClick={() => refetch()}
            disabled={isFetching}
          >
            Try again
          </button>
        </div>
      )}

      <div
        className="metric-grid"
        aria-busy={isPending}
      >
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
                <div className="metric-skeleton" />
              ) : (
                <div className="metric-value">
                  {percentage
                    ? formatPercentage(data?.[key])
                    : formatNumber(data?.[key])}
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
          Overview last updated:{" "}
          {new Date(dataUpdatedAt).toLocaleString()}

          {isFetching && " · Refreshing..."}
        </p>
      )}

      <div className="dashboard-top-grid">
        <ApplicationTrends />
        <TodayActions />
      </div>

      <div className="dashboard-bottom-grid">
        <ApplicationPipeline />
        <HiringConversions />
      </div>
    </div>
  );
}