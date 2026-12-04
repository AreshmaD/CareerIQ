import api from "./client";


// Analyze and save a structured job profile.

export async function analyzeJob(jobId, force = false) {
  const response = await api.post(
    `/jobs/${jobId}/analyze`,
    null,
    {
      params: { force },
      timeout: 360000,
    }
  );

  return response.data;
}


// Retrieve the current saved job profile.

export async function getJobProfile(jobId) {
  const response = await api.get(
    `/jobs/${jobId}/profile`
  );

  return response.data;
}


// Retrieve job profile readiness.

export async function getJobReadiness(jobId) {
  const response = await api.get(
    `/profiles/jobs/${jobId}/readiness`
  );

  return response.data;
}


// Retrieve combined resume-to-job readiness.

export async function getMatchingReadiness(jobId) {
  const response = await api.get(
    `/profiles/jobs/${jobId}/matching-readiness`
  );

  return response.data;
}