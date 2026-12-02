import {
  useQuery,
  useMutation,
  useQueryClient,
  useIsMutating,
} from "@tanstack/react-query";

import { followUpsApi } from "../api/followUps";

export const followUpKeys = {
  all: ["follow-ups"],

  list: (params = {}) => [
    "follow-ups",
    "list",
    params,
  ],

  detail: (id) => [
    "follow-ups",
    "detail",
    String(id),
  ],

  writes: ["follow-ups", "write"],
};

async function refreshFollowUpData(queryClient) {
  await Promise.all([
    queryClient.invalidateQueries({
      queryKey: followUpKeys.all,
    }),

    queryClient.invalidateQueries({
      queryKey: ["analytics"],
    }),
  ]);
}

async function syncFollowUpCache(queryClient, followUp) {
  await queryClient.cancelQueries({
    queryKey: followUpKeys.all,
  });

  queryClient.setQueryData(
    followUpKeys.detail(followUp.id),
    followUp
  );

  const listKeys = [
    followUpKeys.list(),
    followUpKeys.list({
      application_id: String(followUp.application_id),
    }),
  ];

  for (const key of listKeys) {
    queryClient.setQueryData(key, (previous) => {
      if (!previous) return previous;

      const exists = previous.some(
        (item) => item.id === followUp.id
      );

      if (!exists) {
        return [...previous, followUp];
      }

      return previous.map((item) =>
        item.id === followUp.id ? followUp : item
      );
    });
  }

  await refreshFollowUpData(queryClient);
}

async function recoverAfterError(queryClient, error) {
  const status = error.response?.status;

  if (!status || status === 409 || status >= 500) {
    await refreshFollowUpData(queryClient);
  }
}

export function useFollowUps(params = {}) {
  return useQuery({
    queryKey: followUpKeys.list(params),

    queryFn: ({ signal }) =>
      followUpsApi.getAllFollowUps(params, signal),
  });
}

export function useApplicationFollowUps(applicationId) {
  const params = {
    application_id: String(applicationId),
  };

  return useQuery({
    queryKey: followUpKeys.list(params),

    queryFn: ({ signal }) =>
      followUpsApi.getAllFollowUps(params, signal),

    enabled: Boolean(applicationId),
  });
}

export function useFollowUpWritePending() {
  return useIsMutating({
    mutationKey: followUpKeys.writes,
  }) > 0;
}

export function useCreateFollowUp() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationKey: [...followUpKeys.writes, "create"],

    mutationFn: followUpsApi.createFollowUp,

    retry: false,

    onSuccess: (followUp) =>
      syncFollowUpCache(queryClient, followUp),

    onError: (error) =>
      recoverAfterError(queryClient, error),
  });
}

export function useUpdateFollowUp() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationKey: [...followUpKeys.writes, "update"],

    mutationFn: ({ id, payload }) =>
      followUpsApi.updateFollowUp(id, payload),

    retry: false,

    onSuccess: (followUp) =>
      syncFollowUpCache(queryClient, followUp),

    onError: (error) =>
      recoverAfterError(queryClient, error),
  });
}