import apiClient from "./client";

export const applicationsApi = {
  async getApplications(params = {}, signal) {
    const response = await apiClient.get(
      "/applications/",
      { params, signal }
    );

    return response.data;
  },

  async getAllApplications(signal) {
    const records = [];
    const pageSize = 50;
    let skip = 0;

    while (true) {
      const response = await apiClient.get(
        "/applications/",
        {
          params: {
            skip,
            limit: pageSize,
          },
          signal,
        }
      );

      const batch = response.data;

      records.push(...batch);

      if (batch.length < pageSize) {
        break;
      }

      skip += batch.length;
    }

    return records;
  },

  async getApplication(id, signal) {
    const response = await apiClient.get(
      `/applications/${id}`,
      { signal }
    );

    return response.data;
  },

  async createApplication(payload) {
    const response = await apiClient.post(
      "/applications/",
      payload
    );

    return response.data;
  },

  async updateApplication(id, payload) {
    const response = await apiClient.patch(
      `/applications/${id}`,
      payload
    );

    return response.data;
  },

  async getEvents(id, signal) {
    const response = await apiClient.get(
      `/applications/${id}/events`,
      { signal }
    );

    return response.data;
  },
};