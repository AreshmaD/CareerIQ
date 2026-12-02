import { useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Plus,
  Search,
  SearchX,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

import PageHeader from "../components/common/PageHeader";
import QueryState from "../components/common/QueryState";

import JobCard from "../components/jobs/JobCard";
import JobForm from "../components/jobs/JobForm";

import { useJobs } from "../hooks/useJobs";

import "../styles/jobs.css";

const PAGE_SIZE = 12;

export default function Jobs() {
  const navigate = useNavigate();

  const [filters, setFilters] = useState({});
  const [page, setPage] = useState(0);
  const [showForm, setShowForm] = useState(false);

  const query = useJobs({
    ...filters,
    skip: page * PAGE_SIZE,
    limit: PAGE_SIZE + 1,
  });

  const records = query.data || [];
  const jobs = records.slice(0, PAGE_SIZE);
  const hasNextPage = records.length > PAGE_SIZE;

  function handleSearch(event) {
    event.preventDefault();

    const values = new FormData(event.currentTarget);

    const active = values.get("is_active");

    setPage(0);

    setFilters({
      search: values.get("search").trim() || undefined,
      category: values.get("category").trim() || undefined,
      work_type: values.get("work_type") || undefined,
      is_active: active === "" ? undefined : active === "true",
    });
  }

  function handleReset() {
    setFilters({});
    setPage(0);
  }

  return (
    <div className="page">
      <PageHeader
        title="Jobs"
        description="Discover, organize and manage your job opportunities."
      >
        <button
          type="button"
          className="button button-primary"
          onClick={() => setShowForm((value) => !value)}
        >
          <Plus size={18} />
          {showForm ? "Close form" : "Add job"}
        </button>
      </PageHeader>

      {showForm && (
        <JobForm
          onCancel={() => setShowForm(false)}
          onCreated={(job) => {
            setShowForm(false);
            navigate(`/jobs/${job.id}`);
          }}
        />
      )}

      <form
        className="panel job-filters"
        onSubmit={handleSearch}
        onReset={handleReset}
      >
        <div className="filter-grid">
          <label className="form-field">
            Search
            <input
              name="search"
              placeholder="Job title or keyword..."
            />
          </label>

          <label className="form-field">
            Category
            <input
              name="category"
              placeholder="Data Analyst..."
            />
          </label>

          <label className="form-field">
            Work arrangement
            <select name="work_type">
              <option value="">All arrangements</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">Onsite</option>
            </select>
          </label>

          <label className="form-field">
            Status
            <select name="is_active">
              <option value="">All jobs</option>
              <option value="true">Active</option>
              <option value="false">Inactive</option>
            </select>
          </label>
        </div>

        <div className="form-actions">
          <button
            type="reset"
            className="button button-secondary"
          >
            Clear filters
          </button>

          <button
            type="submit"
            className="button button-primary"
          >
            <Search size={16} />
            Search jobs
          </button>
        </div>
      </form>

      <QueryState query={query}>
        {jobs.length === 0 ? (
          <section className="panel empty-state">
            <SearchX size={36} />
            <h3>No matching jobs</h3>
            <p>Try changing your filters or adding a new job.</p>
          </section>
        ) : (
          <div className="jobs-grid">
            {jobs.map((job) => (
              <JobCard key={job.id} job={job} />
            ))}
          </div>
        )}

        <div className="pagination">
          <p>
            {jobs.length > 0
              ? `Showing ${page * PAGE_SIZE + 1}–${
                  page * PAGE_SIZE + jobs.length
                }`
              : "No results"}
          </p>

          <div className="pagination-controls">
            <button
              type="button"
              className="button button-secondary"
              disabled={page === 0 || query.isFetching}
              onClick={() => setPage((value) => value - 1)}
            >
              <ChevronLeft size={16} />
              Previous
            </button>

            <span>Page {page + 1}</span>

            <button
              type="button"
              className="button button-secondary"
              disabled={!hasNextPage || query.isFetching}
              onClick={() => setPage((value) => value + 1)}
            >
              Next
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      </QueryState>
    </div>
  );
}