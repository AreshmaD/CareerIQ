import { Link } from "react-router-dom";

import {
  BriefcaseBusiness,
  ClipboardList,
  Users,
  Award,
  ChartNoAxesCombined,
  CalendarClock,
  ArrowRight,
} from "lucide-react";

import PageHeader from "../components/common/PageHeader";

const metrics = [
  {
    label: "Saved jobs",
    icon: BriefcaseBusiness,
  },
  {
    label: "Applications",
    icon: ClipboardList,
  },
  {
    label: "Interview rate",
    icon: Users,
  },
  {
    label: "Offers received",
    icon: Award,
  },
];

export default function Overview() {
  return (
    <div className="page">
      <PageHeader
        title="Career overview"
        description="Track your progress and make informed career decisions."
      >
        <Link to="/jobs" className="button button-primary">
          View jobs
          <ArrowRight size={16} />
        </Link>
      </PageHeader>

      <div className="metric-grid">
        {metrics.map(({ label, icon: Icon }) => (
          <article className="metric-card" key={label}>
            <div className="metric-heading">
              <span>{label}</span>

              <div className="metric-icon">
                <Icon size={20} />
              </div>
            </div>

            <div className="metric-value">—</div>

            <p className="metric-caption">
              Awaiting API integration
            </p>
          </article>
        ))}
      </div>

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
              Your weekly and monthly activity will
              appear here once the analytics API is connected.
            </p>
          </div>
        </section>

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2>Today's actions</h2>
              <p>Important tasks and reminders.</p>
            </div>

            <Link to="/follow-ups" className="text-link">
              View all
            </Link>
          </div>

          <div className="empty-state">
            <CalendarClock size={32} />

            <h3>Follow-up reminders</h3>

            <p>
              Your upcoming and overdue tasks
              will appear here.
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}