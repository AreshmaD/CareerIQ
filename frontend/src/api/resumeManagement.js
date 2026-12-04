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
    {
      resume_id: resumeId,
    }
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