import apiClient from "./client";

export const jobsApi = {
  async getJobs(params = {}, signal) {
    const response = await apiClient.get("/jobs/", {
      params,
      signal,
    });

    return response.data;
  },

  async getJob(id, signal) {
    const response = await apiClient.get(`/jobs/${id}`, {
      signal,
    });

    return response.data;
  },

  async createJob(payload) {
    const response = await apiClient.post("/jobs/", payload);

    return response.data;
  },
};