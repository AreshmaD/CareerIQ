import { useState } from "react";

import { useQuery } from "@tanstack/react-query";

import {
  getResumeProfile,
} from "../../api/resumeManagement";


// ================================================
// PROFILE FIELD LABELS
// ================================================

const FIELD_LABELS = {
  professional_summary: "Professional Summary",
  summary: "Summary",
  skills: "Technical Skills",
  technical_skills: "Technical Skills",
  employment: "Work Experience",
  work_experience: "Work Experience",
  experience: "Experience",
  education: "Education",
  projects: "Projects",
  certifications: "Certifications",
  languages: "Languages",
  contact: "Contact Information",
  contact_information: "Contact Information",
  evidence: "Supporting Evidence",
  source_evidence: "Supporting Evidence",
  field_of_study: "Field of Study",
  start_date: "Start Date",
  end_date: "End Date",
  issues: "Verification Issues",
  repairs: "Verification Repairs",
  eligible_for_matching: "Matching Eligibility",
};


const PROFILE_ORDER = [
  "professional_summary",
  "summary",
  "skills",
  "technical_skills",
  "employment",
  "work_experience",
  "experience",
  "education",
  "projects",
  "certifications",
  "languages",
];


function formatLabel(key) {
  return (
    FIELD_LABELS[key] ||
    key
      .replaceAll("_", " ")
      .replace(/\b\w/g, (letter) =>
        letter.toUpperCase()
      )
  );
}


function isRecord(value) {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  );
}


function hasValue(value) {
  if (value === null || value === undefined) {
    return false;
  }

  if (typeof value === "string") {
    return value.trim().length > 0;
  }

  if (Array.isArray(value)) {
    return value.some(hasValue);
  }

  if (isRecord(value)) {
    return Object.values(value).some(hasValue);
  }

  return true;
}


function getErrorMessage(error) {
  const detail = error?.response?.data?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  return (
    detail?.message ||
    error?.message ||
    "Unable to retrieve the resume profile."
  );
}


// ================================================
// SUPPORTING EVIDENCE
// ================================================

function EvidenceDetails({ value }) {
  if (!hasValue(value)) {
    return null;
  }

  return (
    <details className="profile-evidence">
      <summary>View supporting evidence</summary>

      <div className="profile-evidence-content">
        <ProfileValue value={value} />
      </div>
    </details>
  );
}


// ================================================
// STRUCTURED PROFILE VALUE RENDERER
// ================================================

function ProfileValue({ value }) {
  if (!hasValue(value)) {
    return (
      <span className="profile-empty-value">
        Not available
      </span>
    );
  }

  if (typeof value === "boolean") {
    return <span>{value ? "Yes" : "No"}</span>;
  }

  if (
    typeof value === "string" ||
    typeof value === "number"
  ) {
    return (
      <span className="profile-text-value">
        {value}
      </span>
    );
  }

  if (Array.isArray(value)) {
    const items = value.filter(hasValue);

    if (
      items.every(
        (item) => typeof item === "string"
      )
    ) {
      return (
        <ul className="profile-value-list">
          {items.map((item, index) => (
            <li key={index}>{item}</li>
          ))}
        </ul>
      );
    }

    return (
      <div className="profile-record-list">
        {items.map((item, index) => (
          <div
            className="profile-record"
            key={index}
          >
            <ProfileValue value={item} />
          </div>
        ))}
      </div>
    );
  }

  if (isRecord(value)) {
    return (
      <div className="profile-object">
        {Object.entries(value)
          .filter(([, item]) => hasValue(item))
          .map(([key, item]) => {
            if (
              key === "evidence" ||
              key === "source_evidence"
            ) {
              return (
                <EvidenceDetails
                  key={key}
                  value={item}
                />
              );
            }

            return (
              <div
                className="profile-field"
                key={key}
              >
                <span className="profile-field-label">
                  {formatLabel(key)}
                </span>

                <ProfileValue value={item} />
              </div>
            );
          })}
      </div>
    );
  }

  return null;
}


// ================================================
// TECHNICAL SKILLS
// ================================================

function SkillsDisplay({ skills }) {
  if (!Array.isArray(skills)) {
    return <ProfileValue value={skills} />;
  }

  const items = skills.filter(hasValue);

  if (
    items.every(
      (item) => typeof item === "string"
    )
  ) {
    return (
      <div className="profile-skills">
        {items.map((skill, index) => (
          <span
            className="profile-skill"
            key={index}
          >
            {skill}
          </span>
        ))}
      </div>
    );
  }

  // Preserve structured skills and their evidence.

  return <ProfileValue value={items} />;
}


// ================================================
// PROFILE CONTENT
// ================================================

function ProfileContent({ profile }) {
  const keys = Object.keys(profile).filter(
    (key) => hasValue(profile[key])
  );

  const orderedKeys = [
    ...PROFILE_ORDER.filter(
      (key) => keys.includes(key)
    ),

    ...keys.filter(
      (key) => !PROFILE_ORDER.includes(key)
    ),
  ];

  if (orderedKeys.length === 0) {
    return (
      <p className="profile-empty-value">
        No structured profile information
        is available.
      </p>
    );
  }

  return (
    <div className="profile-content">
      {orderedKeys.map((key) => (
        <section
          className="profile-section"
          key={key}
        >
          <h4>{formatLabel(key)}</h4>

          {key === "skills" ||
          key === "technical_skills" ? (
            <SkillsDisplay
              skills={profile[key]}
            />
          ) : (
            <ProfileValue
              value={profile[key]}
            />
          )}
        </section>
      ))}
    </div>
  );
}


// ================================================
// VERIFICATION REPORT
// ================================================

function VerificationReport({
  report,
  status,
}) {
  const reviewRequired =
    status === "review_required";

  return (
    <section className="profile-verification">
      <h4>Verification report</h4>

      {reviewRequired ? (
        <div className="profile-review-warning">
          This profile requires human review.
          Review the extracted information and
          verification issues before using it.
        </div>
      ) : (
        <div className="profile-verified-message">
          This profile satisfies the current
          verification checks.
        </div>
      )}

      {isRecord(report) && (
        <details className="profile-report-details">
          <summary>
            View verification details
          </summary>

          <div className="profile-report-content">
            <ProfileValue value={report} />
          </div>
        </details>
      )}

      {!isRecord(report) && (
        <p className="profile-empty-value">
          Detailed verification information
          is unavailable.
        </p>
      )}

      <p className="resume-safety-note">
        Verification does not guarantee that
        every qualification has been extracted
        correctly.
      </p>
    </section>
  );
}


// ================================================
// MAIN PROFILE VIEWER
// ================================================

export default function ResumeProfileView({
  resumeId,
  readinessQuery,
}) {
  const [isOpen, setIsOpen] = useState(false);

  const status =
    readinessQuery.data?.status;

  const canView =
    readinessQuery.isSuccess &&
    (
      status === "verified" ||
      status === "review_required"
    );

  const profileQuery = useQuery({
    queryKey: [
      "resume-profile",
      resumeId,
    ],

    queryFn: () =>
      getResumeProfile(resumeId),

    enabled: isOpen && canView,

    retry: false,

    staleTime: 0,
  });

  const response = profileQuery.data;

  // Support the saved profile response envelope.

  const profile =
    response?.profile ??
    response?.profile_json;

  const verification =
    response?.verification ??
    response?.verification_json;

  return (
    <section className="resume-profile-view">
      <button
        type="button"
        className="resume-button resume-button-secondary"
        disabled={!canView}
        aria-expanded={isOpen && canView}
        onClick={() =>
          setIsOpen((previous) => !previous)
        }
      >
        {isOpen && canView
          ? "Hide AI profile"
          : "View AI profile"}
      </button>

      {!canView && (
        <p className="profile-unavailable-message">
          A current analyzed profile is required
          before its details can be displayed.
        </p>
      )}

      {isOpen && canView && (
        <div className="resume-profile-panel">
          <h3>Structured AI Profile</h3>

          {(profileQuery.isPending ||
            profileQuery.isFetching ||
            readinessQuery.isFetching) && (
            <div
              className="resume-processing-message"
              role="status"
            >
              <span className="resume-spinner" />

              Loading profile...
            </div>
          )}

          {profileQuery.isError &&
            !profileQuery.isFetching && (
              <div
                className="resume-alert"
                role="alert"
              >
                {getErrorMessage(
                  profileQuery.error
                )}
              </div>
            )}

          {profileQuery.isSuccess &&
            !profileQuery.isFetching &&
            !readinessQuery.isFetching && (
              <>
                {isRecord(profile) ? (
                  <>
                    <ProfileContent
                      profile={profile}
                    />

                    <VerificationReport
                      report={verification}
                      status={status}
                    />
                  </>
                ) : (
                  <div
                    className="resume-alert"
                    role="alert"
                  >
                    The saved profile response
                    has an unexpected format.
                  </div>
                )}
              </>
            )}
        </div>
      )}
    </section>
  );
}