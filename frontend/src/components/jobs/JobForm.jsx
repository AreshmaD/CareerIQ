import { useState } from "react";

import {
  useCompaniesList,
  useCreateCompany,
  useCreateJob,
} from "../../hooks/useJobs";

import { getApiErrorMessage } from "../../utils/apiError";

function CompanyForm({ onCreated, onCancel }) {
  const mutation = useCreateCompany();

  function handleSubmit(event) {
    event.preventDefault();

    const values = new FormData(event.currentTarget);

    const payload = {
      name: values.get("name").trim(),
      industry: values.get("industry").trim() || null,
      website: values.get("website").trim() || null,
    };

    mutation.mutate(payload, {
      onSuccess: onCreated,
    });
  }

  return (
    <form className="catalog-form" onSubmit={handleSubmit}>
      <h3>Add company</h3>

      <div className="form-grid">
        <label className="form-field">
          Company name
          <input name="name" required maxLength={200} />
        </label>

        <label className="form-field">
          Industry
          <input name="industry" maxLength={100} />
        </label>

        <label className="form-field full-width">
          Website
          <input
            name="website"
            type="url"
            placeholder="https://example.com"
          />
        </label>
      </div>

      {mutation.isError && (
        <p className="form-error" role="alert">
          {getApiErrorMessage(mutation.error)}
        </p>
      )}

      <div className="form-actions">
        <button
          type="button"
          className="button button-secondary"
          onClick={onCancel}
          disabled={mutation.isPending}
        >
          Cancel
        </button>

        <button
          type="submit"
          className="button button-primary"
          disabled={mutation.isPending}
        >
          {mutation.isPending ? "Saving..." : "Save company"}
        </button>
      </div>
    </form>
  );
}

export default function JobForm({ onCreated, onCancel }) {
  const companiesQuery = useCompaniesList();
  const mutation = useCreateJob();

  const [companyId, setCompanyId] = useState("");
  const [showCompanyForm, setShowCompanyForm] = useState(false);
  const [newCompany, setNewCompany] = useState(null);

  const companies = [...(companiesQuery.data || [])];

  if (
    newCompany &&
    !companies.some((company) => company.id === newCompany.id)
  ) {
    companies.push(newCompany);
  }

  companies.sort((a, b) => a.name.localeCompare(b.name));

  function handleSubmit(event) {
    event.preventDefault();

    const values = new FormData(event.currentTarget);

    const optional = (name) =>
      values.get(name)?.trim() || null;

    const salary = (name) => {
      const value = optional(name);
      return value === null ? null : Number(value);
    };

    const payload = {
      company_id: Number(companyId),
      title: values.get("title").trim(),
      category: optional("category"),
      location: optional("location"),
      work_type: optional("work_type"),
      employment_type: optional("employment_type"),
      salary_min: salary("salary_min"),
      salary_max: salary("salary_max"),
      source: optional("source"),
      job_url: optional("job_url"),
      description: optional("description"),
      is_active: true,
    };

    mutation.mutate(payload, {
      onSuccess: onCreated,
    });
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Add a job opportunity</h2>
          <p>Save an opportunity to your personal catalog.</p>
        </div>
      </div>

      {showCompanyForm && (
        <div className="nested-form">
          <CompanyForm
            onCancel={() => setShowCompanyForm(false)}
            onCreated={(company) => {
              setNewCompany(company);
              setCompanyId(String(company.id));
              setShowCompanyForm(false);
            }}
          />
        </div>
      )}

      <form className="catalog-form" onSubmit={handleSubmit}>
        <div className="form-grid">
          <label className="form-field">
            Job title *
            <input name="title" required maxLength={200} />
          </label>

          <div className="form-field">
            <label htmlFor="job-company">Company *</label>

            <select
              id="job-company"
              value={companyId}
              onChange={(event) =>
                setCompanyId(event.target.value)
              }
              required
              disabled={companiesQuery.isPending}
            >
              <option value="">
                {companiesQuery.isPending
                  ? "Loading companies..."
                  : "Select company"}
              </option>

              {companies.map((company) => (
                <option key={company.id} value={company.id}>
                  {company.name}
                </option>
              ))}
            </select>

            <button
              type="button"
              className="text-link add-company-link"
              onClick={() => setShowCompanyForm(true)}
            >
              + Add new company
            </button>

            {companiesQuery.isError && (
              <div className="form-error">
                {getApiErrorMessage(companiesQuery.error)}

                <button
                  type="button"
                  onClick={() => companiesQuery.refetch()}
                >
                  Retry
                </button>
              </div>
            )}
          </div>

          <label className="form-field">
            Category
            <input
              name="category"
              placeholder="e.g. Data Analyst"
            />
          </label>

          <label className="form-field">
            Location
            <input
              name="location"
              placeholder="e.g. Minneapolis, MN"
            />
          </label>

          <label className="form-field">
            Work arrangement
            <select name="work_type">
              <option value="">Not specified</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">Onsite</option>
            </select>
          </label>

          <label className="form-field">
            Employment type
            <select name="employment_type">
              <option value="">Not specified</option>
              <option value="full-time">Full-time</option>
              <option value="part-time">Part-time</option>
              <option value="contract">Contract</option>
              <option value="internship">Internship</option>
            </select>
          </label>

          <label className="form-field">
            Minimum salary (USD)
            <input
              type="number"
              name="salary_min"
              min="0"
              step="1"
            />
          </label>

          <label className="form-field">
            Maximum salary (USD)
            <input
              type="number"
              name="salary_max"
              min="0"
              step="1"
            />
          </label>

          <label className="form-field">
            Source
            <input
              name="source"
              placeholder="LinkedIn, company website..."
            />
          </label>

          <label className="form-field">
            Job posting URL
            <input
              name="job_url"
              type="url"
              placeholder="https://..."
            />
          </label>

          <label className="form-field full-width">
            Job description
            <textarea
              name="description"
              rows={7}
              placeholder="Paste the job description here..."
            />
          </label>
        </div>

        {mutation.isError && (
          <p className="form-error" role="alert">
            {getApiErrorMessage(mutation.error)}
          </p>
        )}

        <div className="form-actions">
          <button
            type="button"
            className="button button-secondary"
            disabled={mutation.isPending}
            onClick={onCancel}
          >
            Cancel
          </button>

          <button
            type="submit"
            className="button button-primary"
            disabled={mutation.isPending || !companyId}
          >
            {mutation.isPending ? "Saving..." : "Save job"}
          </button>
        </div>
      </form>
    </section>
  );
}