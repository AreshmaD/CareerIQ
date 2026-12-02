import { describe, it, expect } from "vitest";

import {
  APPLICATION_STATUSES,
  ACTIVE_STATUSES,
  PRIORITIES,
  getAllowedTransitions,
} from "../../constants/applicationStatuses";

describe("Application status configuration", () => {
  it("defines ten unique application statuses", () => {
    expect(APPLICATION_STATUSES).toHaveLength(10);

    expect(
      new Set(APPLICATION_STATUSES).size
    ).toBe(10);
  });

  it("defines five active statuses", () => {
    expect(ACTIVE_STATUSES).toEqual([
      "applied",
      "screening",
      "assessment",
      "interview",
      "offer",
    ]);
  });

  it("defines three priority levels", () => {
    expect(PRIORITIES).toEqual([
      "low",
      "medium",
      "high",
    ]);
  });

  it("allows a valid skipped-stage transition", () => {
    expect(
      getAllowedTransitions("applied")
    ).toContain("interview");
  });

  it("allows interview to assessment", () => {
    expect(
      getAllowedTransitions("interview")
    ).toContain("assessment");
  });

  it("prevents interview from returning to applied", () => {
    expect(
      getAllowedTransitions("interview")
    ).not.toContain("applied");
  });

  it("prevents applied from moving directly to accepted", () => {
    expect(
      getAllowedTransitions("applied")
    ).not.toContain("accepted");
  });

  it("allows an offer to be accepted or declined", () => {
    expect(
      getAllowedTransitions("offer")
    ).toEqual([
      "accepted",
      "declined",
      "withdrawn",
      "closed",
    ]);
  });

  it.each([
    "accepted",
    "declined",
    "rejected",
    "withdrawn",
    "closed",
  ])("prevents reopening terminal status %s", (status) => {
    expect(
      getAllowedTransitions(status)
    ).toEqual([]);
  });

  it("returns no transitions for an unknown status", () => {
    expect(
      getAllowedTransitions("unknown")
    ).toEqual([]);
  });

  it("only permits transitions to recognized statuses", () => {
    for (const status of APPLICATION_STATUSES) {
      for (const next of getAllowedTransitions(status)) {
        expect(APPLICATION_STATUSES).toContain(next);
        expect(next).not.toBe(status);
      }
    }
  });
});