import RecordApplication from
  "../components/applications/RecordApplication";

import { Link, useParams } from "react-router-dom";

import {
  ArrowLeft,
  ExternalLink,
  Building2,
} from "lucide-react";

import PageHeader from "../components/common/PageHeader";
import QueryState from "../components/common/QueryState";

import JobIntelligencePanel from
  "../components/jobs/JobIntelligencePanel";

import MatchingReadinessPanel from
  "../components/jobs/MatchingReadinessPanel";

import ProfileReviewPanel from
  "../components/review/ProfileReviewPanel";

import { useJob } from "../hooks/useJobs";

import {
  formatSalary,
  formatStatus,
  safeExternalUrl,
} from "../utils/formatters";

import "../styles/jobs.css";


export default function JobDetails() {
  const { jobId } = useParams();

  const query = useJob(jobId);

  const job = query.data;

  const postingUrl = safeExternalUrl(job?.job_url);

  return (
    <div className="page">

      {/* Back navigation */}

      <Link
        to="/jobs"
        className="text-link job-details-link"
      >
        <ArrowLeft size={16} />
        Back to jobs
      </Link>

      <QueryState query={query}>
        {job && (
          <>

            {/* Job header */}

            <PageHeader
              title={job.title}
              description={
                job.company?.name ||
                "Unknown company"
              }
            >
              {postingUrl && (
                <a
                  href={postingUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="button button-primary"
                >
                  Original posting
                  <ExternalLink size={16} />
                </a>
              )}
            </PageHeader>


            {/* Application management */}

            <RecordApplication
              key={job.id}
              job={job}
            />


            {/* Opportunity details */}

            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2>Opportunity details</h2>

                  <p>
                    Information recorded for this job.
                  </p>
                </div>

                <span
                  className={`job-status ${
                    job.is_active
                      ? "active"
                      : "inactive"
                  }`}
                >
                  {job.is_active
                    ? "Active"
                    : "Inactive"}
                </span>
              </div>

              <dl className="job-detail-grid">
                {[
                  ["Company", job.company?.name],
                  ["Industry", job.company?.industry],
                  ["Category", job.category],
                  ["Location", job.location],
                  [
                    "Work arrangement",
                    formatStatus(job.work_type),
                  ],
                  [
                    "Employment type",
                    job.employment_type,
                  ],
                  [
                    "Salary",
                    formatSalary(
                      job.salary_min,
                      job.salary_max
                    ),
                  ],
                  ["Source", job.source],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt>{label}</dt>

                    <dd>
                      {value || "Not specified"}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>


            {/* Original job description */}

            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2>Job description</h2>

                  <p>
                    Responsibilities and qualifications.
                  </p>
                </div>
              </div>

              <div className="job-description">
                {job.description ||
                  "No description provided."}
              </div>
            </section>


            {/* Job description intelligence */}

            <JobIntelligencePanel key={job.id} />


            {/* Human profile review */}

            <ProfileReviewPanel
              key={`job-review-${job.id}`}
              profileType="job"
              sourceId={job.id}
            />


            {/* Matching readiness */}

            <MatchingReadinessPanel
              key={`matching-${job.id}`}
              jobId={job.id}
            />


            {/* Company details */}

            <section className="panel">
              <div className="panel-header">
                <Building2 size={24} />

                <div className="company-detail">
                  <h2>
                    {job.company?.name || "Company"}
                  </h2>

                  <p>
                    {job.company?.industry ||
                      "Industry not specified"}
                  </p>
                </div>
              </div>

              {safeExternalUrl(
                job.company?.website
              ) && (
                <a
                  href={safeExternalUrl(
                    job.company.website
                  )}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-link job-details-link"
                >
                  Visit company website
                  <ExternalLink size={14} />
                </a>
              )}
            </section>

          </>
        )}
      </QueryState>
    </div>
  );
}