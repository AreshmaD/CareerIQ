export const demoJob = {
  id: 101,
  company_id: 1,
  title: "Associate Data Analyst",
  category: "Data Analyst",
  location: "Minneapolis, MN",
  work_type: "hybrid",
  employment_type: "full-time",
  is_active: true,

  company: {
    id: 1,
    name: "Demo Analytics Company",
  },
};

export const demoApplication = {
  id: 51,
  job_id: 101,
  status: "applied",
  priority: "medium",
  resume_version: "Data Analyst v2",
  applied_at: "2026-12-01T15:00:00Z",
  updated_at: "2026-12-01T15:00:00Z",
  notes: "Applied through company website",
  job: demoJob,
};

export const demoReminder = {
  id: 15,
  application_id: 51,
  task: "Follow up with recruiter",
  due_at: "2026-12-04T16:00:00Z",
  completed: false,
  completed_at: null,
  notes: null,
};