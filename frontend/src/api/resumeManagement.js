import api from "./client";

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

export async function getActiveResume() {
  const response = await api.get(
    "/profiles/active-resume"
  );

  return response.data;
}

export async function setActiveResume(resumeId) {
  const response = await api.put(
    "/profiles/active-resume",
    { resume_id: resumeId }
  );

  return response.data;
}

export async function clearActiveResume() {
  const response = await api.delete(
    "/profiles/active-resume"
  );

  return response.data;
}

export async function getResumeReadiness(resumeId) {
  const response = await api.get(
    `/profiles/resumes/${resumeId}/readiness`
  );

  return response.data;
}


// Upload a resume document.

export async function uploadResume(file) {
  const formData = new FormData();

  formData.append("file", file);

  const response = await api.post(
    "/resumes/upload",
    formData,
    {
      timeout: 60000,
    }
  );

  return response.data;
}


// Extract text from the uploaded document.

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


// Generate a structured AI profile.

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

export async function getResumeProfile(resumeId) {
  const response = await api.get(
    `/resumes/${resumeId}/profile`
  );

  return response.data;
}