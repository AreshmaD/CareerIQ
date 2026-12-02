import { useState } from "react";
import { Link } from "react-router-dom";

import {
  Plus,
  ClipboardList,
  BriefcaseBusiness,
  Award,
  SearchX,
  RefreshCw,
  LayoutGrid,
  Kanban,
} from "lucide-react";

import PageHeader from "../components/common/PageHeader";
import QueryState from "../components/common/QueryState";

import ApplicationCard from "../components/applications/ApplicationCard";
import KanbanBoard from "../components/applications/KanbanBoard";

import { useApplications } from "../hooks/useApplications";

import {
  APPLICATION_STATUSES,
  ACTIVE_STATUSES,
  PRIORITIES,
} from "../constants/applicationStatuses";

import {
  formatNumber,
  formatStatus,
} from "../utils/formatters";

import "../styles/jobs.css";
import "../styles/applications.css";

export default function Applications() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [view, setView] = useState("list");

  const query = useApplications();

  const applications = query.data || [];

  const activeCount = applications.filter(
    (application) =>
      ACTIVE_STATUSES.includes(application.status)
  ).length;

  const offerCount = applications.filter(
    (application) => application.status === "offer"
  ).length;

  const normalizedSearch = search.trim().toLowerCase();

  const filteredApplications = applications.filter(
    (application) => {
      const searchableText = [
        application.job?.title,
        application.job?.company?.name,
        application.job?.category,
        application.resume_version,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();

      const matchesSearch =
        searchableText.includes(normalizedSearch);

      const matchesStatus =
        !status || application.status === status;

      const matchesPriority =
        !priority || application.priority === priority;

      return (
        matchesSearch &&
        matchesStatus &&
        matchesPriority
      );
    }
  );

  const summary = [
    {
      label: "Total applications",
      value: applications.length,
      icon: ClipboardList,
    },
    {
      label: "Active applications",
      value: activeCount,
      icon: BriefcaseBusiness,
    },
    {
      label: "Current offers",
      value: offerCount,
      icon: Award,
    },
  ];

  function clearFilters() {
    setSearch("");
    setStatus("");
    setPriority("");
  }

  return (
    <div className="page">
      <PageHeader
        title="Applications"
        description="Track your progress throughout the hiring process."
      >
        <button
          type="button"
          className="button button-secondary"
          disabled={query.isFetching}
          onClick={() => query.refetch()}
        >
          <RefreshCw
            size={16}
            className={query.isFetching ? "spin" : ""}
          />

          Refresh
        </button>

        <Link
          to="/jobs"
          className="button button-primary"
        >
          <Plus size={17} />
          Record application
        </Link>
      </PageHeader>

      <QueryState query={query}>
        {/* Summary cards */}

        <div className="application-summary-grid">
          {summary.map(({ label, value, icon: Icon }) => (
            <article className="metric-card" key={label}>
              <div className="metric-heading">
                <span>{label}</span>

                <div className="metric-icon">
                  <Icon size={20} />
                </div>
              </div>

              <div className="metric-value">
                {formatNumber(value)}
              </div>
            </article>
          ))}
        </div>

        {/* Search and filters */}

        <section className="panel">
          <div className="application-filter-grid">
            <label className="form-field">
              Search applications

              <input
                value={search}
                placeholder="Job title or company..."
                onChange={(event) =>
                  setSearch(event.target.value)
                }
              />
            </label>

            <label className="form-field">
              Status

              <select
                value={status}
                onChange={(event) =>
                  setStatus(event.target.value)
                }
              >
                <option value="">All statuses</option>

                {APPLICATION_STATUSES.map((value) => (
                  <option key={value} value={value}>
                    {formatStatus(value)}
                  </option>
                ))}
              </select>
            </label>

            <label className="form-field">
              Priority

              <select
                value={priority}
                onChange={(event) =>
                  setPriority(event.target.value)
                }
              >
                <option value="">All priorities</option>

                {PRIORITIES.map((value) => (
                  <option key={value} value={value}>
                    {formatStatus(value)}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="form-actions">
            <button
              type="button"
              className="button button-secondary"
              onClick={clearFilters}
            >
              Clear filters
            </button>
          </div>
        </section>

        {/* View toolbar */}

        <div className="application-view-toolbar">
          <p className="data-updated">
            Showing {filteredApplications.length} of{" "}
            {applications.length} applications
          </p>

          <div
            className="view-switcher"
            aria-label="Application view"
          >
            <button
              type="button"
              className={view === "list" ? "selected" : ""}
              aria-pressed={view === "list"}
              onClick={() => setView("list")}
            >
              <LayoutGrid size={16} />
              List
            </button>

            <button
              type="button"
              className={view === "board" ? "selected" : ""}
              aria-pressed={view === "board"}
              onClick={() => setView("board")}
            >
              <Kanban size={16} />
              Kanban
            </button>
          </div>
        </div>

        {/* Application content */}

        {filteredApplications.length === 0 ? (
          <section className="panel empty-state">
            <SearchX size={35} />

            <h3>No matching applications</h3>

            <p>
              Try changing your filters or record
              a new application from the Jobs page.
            </p>
          </section>
        ) : view === "board" ? (
          <KanbanBoard
            applications={filteredApplications}
          />
        ) : (
          <div className="application-grid">
            {filteredApplications.map((application) => (
              <ApplicationCard
                key={application.id}
                application={application}
              />
            ))}
          </div>
        )}
      </QueryState>
    </div>
  );
}