import api from "./client";


// Retrieve uploaded resumes.

export async function getResumes() {
  const response = await api.get("/resumes/");

  const data = response.data;

  const resumes = Array.isArray(data)
    ? data
    : data.items ?? data.resumes;

  if (!Array.isArray(resumes)) {
    throw new Error("Unexpected resume list response.");
  }

  return resumes;
}


// Retrieve active resume selection.

export async function getActiveResume() {
  const response = await api.get(
    "/profiles/active-resume"
  );

  return response.data;
}


// Select active resume.

export async function setActiveResume(resumeId) {
  const response = await api.put(
    "/profiles/active-resume",
    { resume_id: resumeId }
  );

  return response.data;
}


// Clear active resume selection.

export async function clearActiveResume() {
  const response = await api.delete(
    "/profiles/active-resume"
  );

  return response.data;
}


// Retrieve resume readiness.

export async function getResumeReadiness(resumeId) {
  const response = await api.get(
    `/profiles/resumes/${resumeId}/readiness`
  );

  return response.data;
}


// Upload resume document.

export async function uploadResume(file) {
  const formData = new FormData();

  formData.append("file", file);

  const response = await api.post(
    "/resumes/",
    formData,
    {
      timeout: 60000,
    }
  );

  return response.data;
}


// Extract resume text.

export async function extractResume(resumeId) {
  const response = await api.post(
    `/resumes/${resumeId}/extract`,
    null,
    {
      timeout: 60000,
    }
  );

  return response.data;
}


// Analyze resume using AI.

export async function analyzeResume(resumeId) {
  const response = await api.post(
    `/resumes/${resumeId}/parse`,
    null,
    {
      timeout: 360000,
    }
  );

  return response.data;
}


// Retrieve saved structured resume profile.

export async function getResumeProfile(resumeId) {
  const response = await api.get(
    `/resumes/${resumeId}/profile`
  );

  return response.data;
}