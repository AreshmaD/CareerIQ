import { useQuery } from "@tanstack/react-query";

import { followUpsApi } from "../api/followUps";

export const followUpKeys = {
  all: ["follow-ups"],

  list: (params) => [
    "follow-ups",
    "list",
    params,
  ],

  detail: (id) => [
    "follow-ups",
    "detail",
    String(id),
  ],
};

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