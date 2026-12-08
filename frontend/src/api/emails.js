const BASE_URL = "http://127.0.0.1:8000/api/v1/emails";

async function request(path = "", options = {}) {
  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));

    const message =
      typeof payload.detail === "string"
        ? payload.detail
        : `Request failed (${response.status})`;

    throw new Error(message);
  }

  return response.json();
}

export function getEmails() {
  return request("?limit=200&offset=0");
}

export function getEmail(emailId) {
  return request(`/${emailId}`);
}

export function analyzeEmail(emailId) {
  return request(`/${emailId}/analyze`, {
    method: "POST",
  });
}

export function matchEmail(emailId) {
  return request(`/${emailId}/match`);
}

export function getEmailApprovals() {
  return request("/approvals");
}

export function createEmailProposal(emailId) {
  return request(`/${emailId}/proposals`, {
    method: "POST",
  });
}

export function decideEmailProposal(
  approvalId,
  payload
) {
  return request(
    `/approvals/${approvalId}/decision`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function previewEmailAction(approvalId) {
  return request(
    `/approvals/${approvalId}/preview`
  );
}

export function executeEmailAction(
  approvalId,
  executionKey
) {
  return request(
    `/approvals/${approvalId}/execute`,
    {
      method: "POST",
      body: JSON.stringify({
        expected_execution_key: executionKey,
        confirmed: true,
      }),
    }
  );
}

export function getEmailFollowUp(approvalId) {
  return request(
    `/approvals/${approvalId}/follow-up`
  );
}
