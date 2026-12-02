export const APPLICATION_STATUSES = [
  "applied",
  "screening",
  "assessment",
  "interview",
  "offer",
  "accepted",
  "declined",
  "rejected",
  "withdrawn",
  "closed",
];

export const ACTIVE_STATUSES = [
  "applied",
  "screening",
  "assessment",
  "interview",
  "offer",
];

export const PRIORITIES = [
  "low",
  "medium",
  "high",
];

export const STATUS_COLORS = {
  applied: "#64748b",
  screening: "#2563eb",
  assessment: "#7c3aed",
  interview: "#d97706",
  offer: "#0d9488",
  accepted: "#16a34a",
  declined: "#94a3b8",
  rejected: "#dc2626",
  withdrawn: "#a1a1aa",
  closed: "#475569",
};

export const STATUS_TRANSITIONS = {
  applied: [
    "screening",
    "assessment",
    "interview",
    "offer",
    "rejected",
    "withdrawn",
    "closed",
  ],

  screening: [
    "assessment",
    "interview",
    "offer",
    "rejected",
    "withdrawn",
    "closed",
  ],

  assessment: [
    "interview",
    "offer",
    "rejected",
    "withdrawn",
    "closed",
  ],

  interview: [
    "assessment",
    "offer",
    "rejected",
    "withdrawn",
    "closed",
  ],

  offer: [
    "accepted",
    "declined",
    "withdrawn",
    "closed",
  ],

  accepted: [],
  declined: [],
  rejected: [],
  withdrawn: [],
  closed: [],
};

export function getAllowedTransitions(status) {
  return STATUS_TRANSITIONS[status] || [];
}