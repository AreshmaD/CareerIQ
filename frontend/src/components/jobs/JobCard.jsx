import { Link } from "react-router-dom";

import {
  Building2,
  MapPin,
  Monitor,
  BriefcaseBusiness,
  ChevronRight,
} from "lucide-react";

import {
  formatSalary,
  formatStatus,
} from "../../utils/formatters";

export default function JobCard({ job }) {
  return (
    <article className="job-card">
      <div className="job-card-heading">
        <div className="job-company-icon">
          <Building2 size={23} />
        </div>

        <div className="job-card-title">
          <Link to={`/jobs/${job.id}`}>
            <h2>{job.title}</h2>
          </Link>

          <p>{job.company?.name || "Unknown company"}</p>
        </div>

        <span
          className={`job-status ${
            job.is_active ? "active" : "inactive"
          }`}
        >
          {job.is_active ? "Active" : "Inactive"}
        </span>
      </div>

      <div className="job-metadata">
        <span>
          <MapPin size={15} />
          {job.location || "Not specified"}
        </span>

        <span>
          <Monitor size={15} />
          {formatStatus(job.work_type)}
        </span>

        <span>
          <BriefcaseBusiness size={15} />
          {job.employment_type || "Not specified"}
        </span>
      </div>

      <div className="job-card-footer">
        <div>
          <span className="job-category">
            {job.category || "Uncategorized"}
          </span>

          <p className="job-salary">
            {formatSalary(job.salary_min, job.salary_max)}
          </p>
        </div>

        <Link
          to={`/jobs/${job.id}`}
          className="text-link job-details-link"
        >
          View details
          <ChevronRight size={16} />
        </Link>
      </div>
    </article>
  );
}