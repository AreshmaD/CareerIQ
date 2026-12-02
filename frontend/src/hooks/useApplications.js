import {
  useQuery,
  useMutation,
  useQueryClient,
  useIsMutating,
} from "@tanstack/react-query";

import { applicationsApi } from "../api/applications";

export const applicationKeys = {
  all: ["applications"],

  list: ["applications", "list"],

  detail: (id) => [
    "applications",
    "detail",
    String(id),
  ],

  events: (id) => [
    "applications",
    "events",
    String(id),
  ],

  writes: ["applications", "write"],
};

async function refreshApplicationData(queryClient) {
  await Promise.all([
    queryClient.invalidateQueries({
      queryKey: applicationKeys.all,
    }),

    queryClient.invalidateQueries({
      queryKey: ["analytics"],
    }),
  ]);
}

async function syncApplicationCache(
  queryClient,
  application
) {
  const detailKey = applicationKeys.detail(
    application.id
  );

  // Prevent older in-flight requests from
  // overwriting the confirmed mutation response.
  await Promise.all([
    queryClient.cancelQueries({
      queryKey: applicationKeys.list,
      exact: true,
    }),

    queryClient.cancelQueries({
      queryKey: detailKey,
      exact: true,
    }),
  ]);

  // Update the individual application cache.
  queryClient.setQueryData(
    detailKey,
    application
  );

  // Update the existing application list cache.
  queryClient.setQueryData(
    applicationKeys.list,
    (previous) => {
      if (!previous) return previous;

      const exists = previous.some(
        (item) => item.id === application.id
      );

      if (!exists) {
        return [application, ...previous];
      }

      return previous.map((item) =>
        item.id === application.id
          ? application
          : item
      );
    }
  );

  // Retrieve canonical ordering, history
  // and recalculated analytics.
  await refreshApplicationData(queryClient);
}

async function recoverAfterWriteError(
  queryClient,
  error
) {
  const status = error.response?.status;

  // Network failures and server errors can leave
  // the outcome of a write uncertain.
  if (!status || status === 409 || status >= 500) {
    await refreshApplicationData(queryClient);
  }
}

export function useApplications() {
  return useQuery({
    queryKey: applicationKeys.list,

    queryFn: ({ signal }) =>
      applicationsApi.getAllApplications(signal),
  });
}

export function useApplication(id) {
  return useQuery({
    queryKey: applicationKeys.detail(id),

    queryFn: ({ signal }) =>
      applicationsApi.getApplication(id, signal),

    enabled: Boolean(id),
  });
}

export function useApplicationEvents(id) {
  return useQuery({
    queryKey: applicationKeys.events(id),

    queryFn: ({ signal }) =>
      applicationsApi.getEvents(id, signal),

    enabled: Boolean(id),
  });
}

export function useApplicationWritePending() {
  return useIsMutating({
    mutationKey: applicationKeys.writes,
  }) > 0;
}

export function useCreateApplication() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationKey: [
      ...applicationKeys.writes,
      "create",
    ],

    mutationFn: applicationsApi.createApplication,

    retry: false,

    onSuccess: (application) =>
      syncApplicationCache(
        queryClient,
        application
      ),

    onError: (error) =>
      recoverAfterWriteError(queryClient, error),
  });
}

export function useUpdateApplication() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationKey: [
      ...applicationKeys.writes,
      "update",
    ],

    mutationFn: ({ id, payload }) =>
      applicationsApi.updateApplication(
        id,
        payload
      ),

    retry: false,

    onSuccess: (application) =>
      syncApplicationCache(
        queryClient,
        application
      ),

    onError: (error) =>
      recoverAfterWriteError(queryClient, error),
  });
}