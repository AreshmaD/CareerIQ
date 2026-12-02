import apiClient from "./client";

async function fetchAnalytics(endpoint, params, signal) {
  const response = await apiClient.get(
    `/analytics/${endpoint}`,
    {
      params,
      signal,
    }
  );

  return response.data;
}

export const analyticsApi = {
  getOverview: (signal) =>
    fetchAnalytics("overview", {}, signal),

  getPipeline: (signal) =>
    fetchAnalytics("pipeline", {}, signal),

  getConversions: (signal) =>
    fetchAnalytics("conversions", {}, signal),

  getTrends: (params, signal) =>
    fetchAnalytics("trends", params, signal),

  getCategories: (signal) =>
    fetchAnalytics("categories", {}, signal),

  getCompanies: (signal) =>
    fetchAnalytics("companies", {}, signal),

  getResumes: (signal) =>
    fetchAnalytics("resumes", {}, signal),

  getFollowUps: (params, signal) =>
    fetchAnalytics("follow-ups", params, signal),
};