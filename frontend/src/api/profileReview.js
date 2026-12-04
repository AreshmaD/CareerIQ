import api from "./client";


function getResourceType(profileType) {
  if (profileType === "resume") {
    return "resumes";
  }

  if (profileType === "job") {
    return "jobs";
  }

  throw new Error("Unsupported profile type.");
}


export async function getProfileReview(
  profileType,
  sourceId
) {
  const resource = getResourceType(profileType);

  const response = await api.get(
    `/profiles/${resource}/${sourceId}/review`
  );

  return response.data;
}


export async function acknowledgeProfileReview(
  profileType,
  sourceId,
  payload
) {
  const resource = getResourceType(profileType);

  const response = await api.post(
    `/profiles/${resource}/${sourceId}/review`,
    payload
  );

  return response.data;
}


export async function getProfileReviewHistory(
  profileType,
  sourceId
) {
  const resource = getResourceType(profileType);

  const response = await api.get(
    `/profiles/${resource}/${sourceId}/review/history`
  );

  return response.data;
}