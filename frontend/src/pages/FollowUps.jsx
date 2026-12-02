import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import {
  Plus,
  RefreshCw,
  AlertCircle,
  CalendarClock,
  CalendarDays,
  CheckCircle,
  SearchX,
} from "lucide-react";

import PageHeader from "../components/common/PageHeader";
import QueryState from "../components/common/QueryState";

import FollowUpForm from "../components/followups/FollowUpForm";
import FollowUpCard from "../components/followups/FollowUpCard";

import { useApplications } from "../hooks/useApplications";

import {
  useFollowUps,
  useFollowUpWritePending,
} from "../hooks/useFollowUps";

import {
  getReminderUrgency,
  sortFollowUps,
} from "../utils/followUpDates";

import "../styles/jobs.css";
import "../styles/applications.css";
import "../styles/followups.css";

export default function FollowUps() {
  const [searchParams] = useSearchParams();

  const defaultApplicationId =
    searchParams.get("applicationId") || "";

  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("pending");

  const [editor, setEditor] = useState(() =>
    defaultApplicationId ? { mode: "create" } : null
  );

  const [message, setMessage] = useState("");

  const query = useFollowUps();
  const applicationsQuery = useApplications();
  const writePending = useFollowUpWritePending();

  const reminders = query.data || [];
  const applications = applicationsQuery.data || [];

  const applicationMap = new Map(
    applications.map((item) => [item.id, item])
  );

  const counts = {
    overdue: 0,
    today: 0,
    upcoming: 0,
    completed: 0,
  };

  const now = new Date();

  for (const reminder of reminders) {
    const urgency = getReminderUrgency(reminder, now);

    if (urgency in counts) {
      counts[urgency] += 1;
    }
  }

  const summary = [
    {
      label: "Overdue",
      value: counts.overdue,
      icon: AlertCircle,
      color: "#b91c1c",
      filter: "overdue",
    },
    {
      label: "Due today",
      value: counts.today,
      icon: CalendarClock,
      color: "#b45309",
      filter: "today",
    },
    {
      label: "Upcoming",
      value: counts.upcoming,
      icon: CalendarDays,
      color: "#0f766e",
      filter: "upcoming",
    },
    {
      label: "Completed",
      value: counts.completed,
      icon: CheckCircle,
      color: "#16a34a",
      filter: "completed",
    },
  ];

  const filtered = sortFollowUps(
    reminders.filter((reminder) => {
      const application = applicationMap.get(
        reminder.application_id
      );

      const urgency = getReminderUrgency(reminder, now);

      const searchableText = [
        reminder.task,
        reminder.notes,
        application?.job?.title,
        application?.job?.company?.name,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();

      const matchesSearch = searchableText.includes(
        search.trim().toLowerCase()
      );

      const matchesFilter =
        filter === "all" ||
        (filter === "pending" && !reminder.completed) ||
        filter === urgency;

      return matchesSearch && matchesFilter;
    })
  );

  function openCreateForm() {
    setMessage("");
    setEditor({ mode: "create" });
  }

  function openEditForm(reminder) {
    setMessage("");
    setEditor({ mode: "edit", reminder });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function handleSaved() {
    setEditor(null);
    setFilter("all");
    setSearch("");
    setMessage("Reminder saved successfully.");
  }

  return (
    <div className="page">
      <PageHeader
        title="Follow-ups"
        description="Manage reminders and stay on top of your job search."
      >
        <button
          type="button"
          className="button button-secondary"
          disabled={
            query.isFetching || applicationsQuery.isFetching
          }
          onClick={() => {
            query.refetch();
            applicationsQuery.refetch();
          }}
        >
          <RefreshCw
            size={16}
            className={query.isFetching ? "spin" : ""}
          />
          Refresh
        </button>

        <button
          type="button"
          className="button button-primary"
          disabled={writePending || Boolean(editor)}
          onClick={openCreateForm}
        >
          <Plus size={17} />
          Add reminder
        </button>
      </PageHeader>

      {message && (
        <div className="reminder-success" role="status">
          <CheckCircle size={18} />
          {message}
        </div>
      )}

      {applicationsQuery.isError && (
        <div className="error-banner" role="alert">
          <AlertCircle size={20} />

          <div>
            <strong>Unable to load applications</strong>
            <p>
              Reminders remain available, but some
              application information may be missing.
            </p>
          </div>

          <button
            type="button"
            className="button button-secondary"
            onClick={() => applicationsQuery.refetch()}
          >
            Retry
          </button>
        </div>
      )}

      {editor && (
        <>
          {editor.mode === "create" &&
          applicationsQuery.isSuccess &&
          applications.length === 0 ? (
            <section className="panel empty-state">
              <CalendarClock size={30} />
              <h3>No applications available</h3>

              <p>
                Record an application before creating
                a follow-up reminder.
              </p>

              <Link to="/jobs" className="text-link">
                Browse jobs
              </Link>

              <button
                type="button"
                className="button button-secondary"
                onClick={() => setEditor(null)}
              >
                Cancel
              </button>
            </section>
          ) : (
            <FollowUpForm
              key={editor.reminder?.id || "new"}
              reminder={editor.reminder}
              applications={applications}
              applicationsReady={
                applicationsQuery.isSuccess &&
                applications.length > 0
              }
              defaultApplicationId={defaultApplicationId}
              onCancel={() => setEditor(null)}
              onSaved={handleSaved}
            />
          )}
        </>
      )}

      <QueryState query={query}>
        <div className="metric-grid">
          {summary.map(
            ({ label, value, icon: Icon, color, filter: key }) => (
              <button
                type="button"
                key={key}
                className={`metric-card reminder-metric ${
                  filter === key ? "selected" : ""
                }`}
                aria-pressed={filter === key}
                onClick={() => setFilter(key)}
              >
                <div className="metric-heading">
                  <span>{label}</span>
                  <Icon size={21} color={color} />
                </div>

                <div
                  className="metric-value"
                  style={{ color }}
                >
                  {value}
                </div>
              </button>
            )
          )}
        </div>

        <section className="panel">
          <div className="reminder-filter-grid">
            <label className="form-field">
              Search reminders

              <input
                value={search}
                placeholder="Task, company or job title..."
                onChange={(event) =>
                  setSearch(event.target.value)
                }
              />
            </label>

            <label className="form-field">
              Status

              <select
                value={filter}
                onChange={(event) =>
                  setFilter(event.target.value)
                }
              >
                <option value="all">All reminders</option>
                <option value="pending">Pending</option>
                <option value="overdue">Overdue</option>
                <option value="today">Due today</option>
                <option value="upcoming">Upcoming</option>
                <option value="completed">Completed</option>
              </select>
            </label>
          </div>

          <div className="form-actions">
            <button
              type="button"
              className="button button-secondary"
              onClick={() => {
                setSearch("");
                setFilter("all");
              }}
            >
              Clear filters
            </button>
          </div>
        </section>

        <p className="data-updated">
          Showing {filtered.length} of {reminders.length} reminders
          {" · "}
          Central Time
        </p>

        {filtered.length === 0 ? (
          <section className="panel empty-state">
            <SearchX size={35} />

            <h3>No matching reminders</h3>

            <p>
              Add a reminder or change your current filters.
            </p>
          </section>
        ) : (
          <div className="reminder-grid">
            {filtered.map((reminder) => (
              <FollowUpCard
                key={reminder.id}
                reminder={reminder}
                application={applicationMap.get(
                  reminder.application_id
                )}
                onEdit={(item) => {
                  if (!editor && !writePending) {
                    openEditForm(item);
                  }
                }}
              />
            ))}
          </div>
        )}
      </QueryState>
    </div>
  );
}