import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import { applicationsApi } from "../api/applications";

function refreshApplicationData(queryClient) {
  return Promise.all([
    queryClient.invalidateQueries({
      queryKey: ["applications"],
    }),

    queryClient.invalidateQueries({
      queryKey: ["analytics"],
    }),
  ]);
}

export function useApplications() {
  return useQuery({
    queryKey: ["applications", "list"],

    queryFn: ({ signal }) =>
      applicationsApi.getAllApplications(signal),
  });
}

export function useApplication(id) {
  return useQuery({
    queryKey: ["applications", "detail", id],

    queryFn: ({ signal }) =>
      applicationsApi.getApplication(id, signal),

    enabled: Boolean(id),
  });
}

export function useApplicationEvents(id) {
  return useQuery({
    queryKey: ["applications", "events", id],

    queryFn: ({ signal }) =>
      applicationsApi.getEvents(id, signal),

    enabled: Boolean(id),
  });
}

export function useCreateApplication() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: applicationsApi.createApplication,

    onSuccess: () =>
      refreshApplicationData(queryClient),
  });
}

export function useUpdateApplication() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, payload }) =>
      applicationsApi.updateApplication(id, payload),

    onSuccess: () =>
      refreshApplicationData(queryClient),
  });
}