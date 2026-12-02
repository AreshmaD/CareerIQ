import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import { jobsApi } from "../api/jobs";
import { companiesApi } from "../api/companies";

export function useJobs(params = {}) {
  return useQuery({
    queryKey: ["jobs", "list", params],

    queryFn: ({ signal }) =>
      jobsApi.getJobs(params, signal),
  });
}

export function useJob(id) {
  return useQuery({
    queryKey: ["jobs", "detail", id],

    queryFn: ({ signal }) =>
      jobsApi.getJob(id, signal),

    enabled: Boolean(id),
  });
}

export function useCompaniesList() {
  return useQuery({
    queryKey: ["companies", "list"],

    queryFn: ({ signal }) =>
      companiesApi.getCompanies(signal),
  });
}

export function useCreateCompany() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: companiesApi.createCompany,

    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["companies"],
        }),

        queryClient.invalidateQueries({
          queryKey: ["analytics"],
        }),
      ]);
    },
  });
}

export function useCreateJob() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: jobsApi.createJob,

    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["jobs"],
        }),

        queryClient.invalidateQueries({
          queryKey: ["analytics"],
        }),
      ]);
    },
  });
}