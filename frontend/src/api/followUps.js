import apiClient from "./client";

export const followUpsApi = {
  async getFollowUps(params = {}, signal) {
    const response = await apiClient.get(
      "/follow-ups/",
      {
        params,
        signal,
      }
    );

    return response.data;
  },

  async getAllFollowUps(params = {}, signal) {
    const records = [];
    const pageSize = 50;
    let skip = 0;

    while (true) {
      const batch = await this.getFollowUps(
        {
          ...params,
          skip,
          limit: pageSize,
        },
        signal
      );

      records.push(...batch);

      if (batch.length < pageSize) {
        break;
      }

      skip += batch.length;
    }

    return records;
  },

  async getFollowUp(id, signal) {
    const response = await apiClient.get(
      `/follow-ups/${id}`,
      { signal }
    );

    return response.data;
  },

  async createFollowUp(payload) {
    const response = await apiClient.post(
      "/follow-ups/",
      payload
    );

    return response.data;
  },

  async updateFollowUp(id, payload) {
    const response = await apiClient.patch(
      `/follow-ups/${id}`,
      payload
    );

    return response.data;
  },
};