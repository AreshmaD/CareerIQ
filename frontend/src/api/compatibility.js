import api from "./client";

export async function getMatchingStatus(jobId, signal) {
  const response = await api.get(
    `/jobs/${jobId}/matching/status`,
    { signal }
  );

  return response.data;
}

export async function calculateCompatibility(
  jobId,
  expectedCacheKey,
  allowProvisional = false
) {
  const response = await api.post(
    `/jobs/${jobId}/match`,
    {
      expected_cache_key: expectedCacheKey,
      allow_provisional: allowProvisional,
    },
    {
      timeout: 360000,
    }
  );

  return response.data;
}

export async function getSavedCompatibility(
  jobId,
  allowProvisional = false,
  signal
) {
  const response = await api.get(
    `/jobs/${jobId}/match`,
    {
      params: {
        allow_provisional: allowProvisional,
      },
      signal,
    }
  );

  return response.data;
}