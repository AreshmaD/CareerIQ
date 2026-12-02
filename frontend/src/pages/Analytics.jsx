import { useState } from "react";

import {
  useQueryClient,
  useIsFetching,
} from "@tanstack/react-query";

import {
  RefreshCw,
  ChartNoAxesCombined,
  BriefcaseBusiness,
  Building2,
  FileText,
  Info,
} from "lucide-react";

import PageHeader from "../components/common/PageHeader";

import AnalyticsSummary
  from "../components/analytics/AnalyticsSummary";

import PerformanceComparison
  from "../components/analytics/PerformanceComparison";

import ApplicationTrends
  from "../components/charts/ApplicationTrends";

import ApplicationPipeline
  from "../components/dashboard/ApplicationPipeline";

import HiringConversions
  from "../components/dashboard/HiringConversions";

import {
  useCategories,
  useCompanies,
  useResumes,
} from "../hooks/useAnalytics";

import "../styles/jobs.css";
import "../styles/dashboard.css";
import "../styles/analytics.css";

const tabs = [
  {
    value: "outcomes",
    label: "Hiring outcomes",
    icon: ChartNoAxesCombined,
  },
  {
    value: "categories",
    label: "Job categories",
    icon: BriefcaseBusiness,
  },
  {
    value: "companies",
    label: "Companies",
    icon: Building2,
  },
  {
    value: "resumes",
    label: "Resume versions",
    icon: FileText,
  },
];

function CategoryAnalytics() {
  const query = useCategories();

  return (
    <PerformanceComparison
      title="Job category performance"
      description="Compare hiring outcomes across different career paths."
      groupLabel="Category"
      query={query}
    />
  );
}

function CompanyAnalytics() {
  const query = useCompanies();

  return (
    <PerformanceComparison
      title="Company performance"
      description="Understand your recorded hiring outcomes by employer."
      groupLabel="Company"
      query={query}
    />
  );
}

function ResumeAnalytics() {
  const query = useResumes();

  return (
    <PerformanceComparison
      title="Resume version performance"
      description="Compare historical outcomes associated with each resume version."
      groupLabel="Resume version"
      query={query}
    />
  );
}

export default function Analytics() {
  const [activeTab, setActiveTab] = useState("outcomes");

  const queryClient = useQueryClient();

  const isFetching =
    useIsFetching({
      queryKey: ["analytics"],
    }) > 0;

  function refreshAnalytics() {
    return queryClient.invalidateQueries({
      queryKey: ["analytics"],
    });
  }

  return (
    <div className="page">
      <PageHeader
        title="Career analytics"
        description="Understand your job search performance and make data-informed decisions."
      >
        <button
          type="button"
          className="button button-secondary"
          disabled={isFetching}
          onClick={refreshAnalytics}
        >
          <RefreshCw
            size={16}
            className={isFetching ? "spin" : ""}
          />

          Refresh analytics
        </button>
      </PageHeader>

      <div className="analytics-scope">
        <span className="analytics-scope-dot" />

        All-time analytics from recorded applications
      </div>

      <AnalyticsSummary />

      <div
        className="analytics-tabs"
        role="group"
        aria-label="Analytics sections"
      >
        {tabs.map(({ value, label, icon: Icon }) => (
          <button
            type="button"
            key={value}
            className={activeTab === value ? "selected" : ""}
            aria-pressed={activeTab === value}
            onClick={() => setActiveTab(value)}
          >
            <Icon size={17} />
            {label}
          </button>
        ))}
      </div>

      {activeTab === "outcomes" && (
        <>
          <ApplicationTrends />

          <div className="dashboard-bottom-grid">
            <ApplicationPipeline />
            <HiringConversions />
          </div>
        </>
      )}

      {activeTab === "categories" && (
        <CategoryAnalytics />
      )}

      {activeTab === "companies" && (
        <CompanyAnalytics />
      )}

      {activeTab === "resumes" && (
        <ResumeAnalytics />
      )}

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Understanding your analytics</h2>
            <p>Metric definitions and limitations.</p>
          </div>

          <Info size={20} />
        </div>

        <div className="analytics-definitions">
          <div>
            <h3>Historical outcomes</h3>

            <p>
              An application that reached an interview
              remains part of the historical interview
              count even if it was later rejected.
            </p>
          </div>

          <div>
            <h3>Response definition</h3>

            <p>
              Responses are inferred from qualifying
              recorded hiring events, including rejections.
              They do not necessarily represent positive
              employer responses.
            </p>
          </div>

          <div>
            <h3>Sample size</h3>

            <p>
              Small groups can produce unstable rates.
              Larger samples provide more information
              but do not guarantee reliable conclusions.
            </p>
          </div>

          <div>
            <h3>Association, not causation</h3>

            <p>
              Differences in resume performance may
              also reflect role requirements, experience,
              competition and application timing.
            </p>
          </div>

          <div>
            <h3>Data coverage</h3>

            <p>
              Analytics depend on the completeness
              and accuracy of your recorded applications
              and hiring events. Pending applications
              may have outcomes that are not yet known.
            </p>
          </div>

          <div>
            <h3>Time periods</h3>

            <p>
              Summary metrics and group comparisons
              are all-time. Application activity charts
              display the selected weekly or monthly period.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}