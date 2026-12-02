import {
  Mail,
  Users,
  Award,
  Clock,
  BriefcaseBusiness,
  ClipboardList,
} from "lucide-react";

import QueryState from "../common/QueryState";

import { useOverview } from "../../hooks/useAnalytics";

import {
  formatNumber,
  formatPercentage,
} from "../../utils/formatters";

const metrics = [
  {
    label: "Application rate",
    key: "application_rate",
    icon: BriefcaseBusiness,
    type: "percentage",
    caption: "Saved jobs converted into applications",
  },
  {
    label: "Total applications",
    key: "total_applications",
    icon: ClipboardList,
    type: "number",
    caption: "All recorded applications",
  },
  {
    label: "Response rate",
    key: "response_rate",
    icon: Mail,
    type: "percentage",
    caption: "Applications with recorded responses",
  },
  {
    label: "Interview rate",
    key: "interview_rate",
    icon: Users,
    type: "percentage",
    caption: "Applications reaching interview",
  },
  {
    label: "Offer rate",
    key: "offer_rate",
    icon: Award,
    type: "percentage",
    caption: "Applications reaching offer",
  },
  {
    label: "Average response time",
    key: "average_response_days",
    icon: Clock,
    type: "days",
    caption: "Among applications with recorded responses",
  },
];

function formatValue(value, type) {
  if (value == null) return "—";

  if (type === "percentage") {
    return formatPercentage(value);
  }

  if (type === "days") {
    return `${Number(value).toFixed(1)} days`;
  }

  return formatNumber(value);
}

export default function AnalyticsSummary() {
  const query = useOverview();

  return (
    <QueryState query={query}>
      <div className="analytics-summary-grid">
        {metrics.map(
          ({ label, key, icon: Icon, type, caption }) => (
            <article className="metric-card" key={key}>
              <div className="metric-heading">
                <span>{label}</span>

                <div className="metric-icon">
                  <Icon size={20} />
                </div>
              </div>

              <div className="metric-value">
                {formatValue(query.data?.[key], type)}
              </div>

              <p className="metric-caption">
                {caption}
              </p>
            </article>
          )
        )}
      </div>

      {query.data?.total_applications === 0 && (
        <p className="chart-note">
          No applications have been recorded.
          Outcome rates are not yet informative.
        </p>
      )}
    </QueryState>
  );
}