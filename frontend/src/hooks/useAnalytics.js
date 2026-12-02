import { useQuery } from "@tanstack/react-query";

import { analyticsApi } from "../api/analytics";

export function useOverview() {
  return useQuery({
    queryKey: ["analytics", "overview"],

    queryFn: ({ signal }) =>
      analyticsApi.getOverview(signal),
  });
}

export function usePipeline() {
  return useQuery({
    queryKey: ["analytics", "pipeline"],

    queryFn: ({ signal }) =>
      analyticsApi.getPipeline(signal),
  });
}

export function useConversions() {
  return useQuery({
    queryKey: ["analytics", "conversions"],

    queryFn: ({ signal }) =>
      analyticsApi.getConversions(signal),
  });
}

export function useTrends({
  interval = "weekly",
  periods = 12,
  as_of,
} = {}) {
  const params = {
    interval,
    periods,
    as_of,
  };

  return useQuery({
    queryKey: ["analytics", "trends", params],

    queryFn: ({ signal }) =>
      analyticsApi.getTrends(params, signal),
  });
}

export function useCategories() {
  return useQuery({
    queryKey: ["analytics", "categories"],

    queryFn: ({ signal }) =>
      analyticsApi.getCategories(signal),
  });
}

export function useCompanies() {
  return useQuery({
    queryKey: ["analytics", "companies"],

    queryFn: ({ signal }) =>
      analyticsApi.getCompanies(signal),
  });
}

export function useResumes() {
  return useQuery({
    queryKey: ["analytics", "resumes"],

    queryFn: ({ signal }) =>
      analyticsApi.getResumes(signal),
  });
}

export function useFollowUpWorkload({
  timezone_name = "America/Chicago",
  limit = 10,
  as_of,
} = {}) {
  const params = {
    timezone_name,
    limit,
    as_of,
  };

  return useQuery({
    queryKey: ["analytics", "follow-ups", params],

    queryFn: ({ signal }) =>
      analyticsApi.getFollowUps(params, signal),
  });
}