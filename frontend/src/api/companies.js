import apiClient from "./client";

export const companiesApi = {
  async getCompanies(signal) {
    const response = await apiClient.get("/companies/", {
      params: {
        skip: 0,
        limit: 100,
      },
      signal,
    });

    return response.data;
  },

  async createCompany(payload) {
    const response = await apiClient.post(
      "/companies/",
      payload
    );

    return response.data;
  },
};