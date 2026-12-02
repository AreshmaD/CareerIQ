import { describe, it, expect } from "vitest";

import {
  formatNumber,
  formatPercentage,
  formatSalary,
  formatStatus,
  formatCalendarDate,
  formatUtcDateTime,
  safeExternalUrl,
} from "../../utils/formatters";

describe("Number formatting", () => {
  it("formats large numbers", () => {
    expect(formatNumber(12500)).toBe("12,500");
  });

  it("preserves zero", () => {
    expect(formatNumber(0)).toBe("0");
  });

  it("handles missing values", () => {
    expect(formatNumber(null)).toBe("—");
    expect(formatNumber(undefined)).toBe("—");
  });

  it("formats percentages to one decimal place", () => {
    expect(formatPercentage(42.36)).toBe("42.4%");
    expect(formatPercentage(0)).toBe("0.0%");
  });

  it("handles missing percentages", () => {
    expect(formatPercentage(null)).toBe("—");
  });
});

describe("Salary formatting", () => {
  it("formats a complete salary range", () => {
    expect(
      formatSalary(65000, 85000)
    ).toBe("$65,000 – $85,000");
  });

  it("formats equal minimum and maximum salaries", () => {
    expect(
      formatSalary(75000, 75000)
    ).toBe("$75,000");
  });

  it("handles a minimum-only salary", () => {
    expect(
      formatSalary(65000, null)
    ).toBe("From $65,000");
  });

  it("handles a maximum-only salary", () => {
    expect(
      formatSalary(null, 85000)
    ).toBe("Up to $85,000");
  });

  it("handles undisclosed salaries", () => {
    expect(
      formatSalary(null, null)
    ).toBe("Salary not disclosed");
  });
});

describe("Status formatting", () => {
  it("formats a standard status", () => {
    expect(formatStatus("interview")).toBe("Interview");
  });

  it("formats underscore-separated values", () => {
    expect(formatStatus("in_progress")).toBe("In Progress");
  });

  it("handles missing statuses", () => {
    expect(formatStatus(null)).toBe("Unknown");
  });
});

describe("Date formatting", () => {
  it("preserves UTC calendar dates", () => {
    expect(
      formatCalendarDate("2026-12-01")
    ).toBe("Dec 1");
  });

  it("interprets naive timestamps as UTC", () => {
    expect(
      formatUtcDateTime("2026-12-01T15:00:00")
    ).toBe(
      formatUtcDateTime("2026-12-01T15:00:00Z")
    );
  });

  it("converts winter timestamps to Central Time", () => {
    const formatted = formatUtcDateTime(
      "2026-12-01T15:00:00Z"
    );

    expect(formatted).toContain("9:00 AM");
  });

  it("converts summer timestamps to Central Time", () => {
    const formatted = formatUtcDateTime(
      "2026-07-01T15:00:00Z"
    );

    expect(formatted).toContain("10:00 AM");
  });
});

describe("External URL validation", () => {
  it("allows HTTPS URLs", () => {
    expect(
      safeExternalUrl("https://example.com/jobs")
    ).toBe("https://example.com/jobs");
  });

  it("allows HTTP URLs", () => {
    expect(
      safeExternalUrl("http://example.com")
    ).toBe("http://example.com/");
  });

  it.each([
    "javascript:alert(1)",
    "data:text/html,hello",
    "file:///private/file.txt",
    "not-a-url",
    "",
    null,
  ])("rejects unsupported URL: %s", (value) => {
    expect(safeExternalUrl(value)).toBeNull();
  });
});