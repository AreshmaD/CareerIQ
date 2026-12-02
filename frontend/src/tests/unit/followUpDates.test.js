import { describe, it, expect } from "vitest";

import {
  parseUtcDate,
  getReminderUrgency,
  toLocalDateTimeInput,
  sortFollowUps,
} from "../../utils/followUpDates";

const NOW = new Date("2026-12-01T18:00:00Z");

describe("UTC timestamp parsing", () => {
  it("interprets naive timestamps as UTC", () => {
    expect(
      parseUtcDate("2026-12-01T15:00:00").toISOString()
    ).toBe("2026-12-01T15:00:00.000Z");
  });

  it("preserves explicitly specified offsets", () => {
    expect(
      parseUtcDate(
        "2026-12-01T09:00:00-06:00"
      ).toISOString()
    ).toBe("2026-12-01T15:00:00.000Z");
  });

  it("handles invalid timestamps", () => {
    expect(parseUtcDate("invalid-date")).toBeNull();
    expect(parseUtcDate(null)).toBeNull();
  });
});

describe("Reminder urgency", () => {
  it("classifies yesterday as overdue", () => {
    expect(
      getReminderUrgency(
        {
          completed: false,
          due_at: "2026-11-30T18:00:00Z",
        },
        NOW
      )
    ).toBe("overdue");
  });

  it("classifies earlier today as due today", () => {
    expect(
      getReminderUrgency(
        {
          completed: false,
          due_at: "2026-12-01T08:00:00Z",
        },
        NOW
      )
    ).toBe("today");
  });

  it("classifies tomorrow as upcoming", () => {
    expect(
      getReminderUrgency(
        {
          completed: false,
          due_at: "2026-12-02T18:00:00Z",
        },
        NOW
      )
    ).toBe("upcoming");
  });

  it("prioritizes completed status", () => {
    expect(
      getReminderUrgency(
        {
          completed: true,
          due_at: "2026-11-01T18:00:00Z",
        },
        NOW
      )
    ).toBe("completed");
  });

  it("handles an invalid due date", () => {
    expect(
      getReminderUrgency(
        {
          completed: false,
          due_at: "invalid",
        },
        NOW
      )
    ).toBe("unknown");
  });
});

describe("Central Time calendar boundaries", () => {
  it("treats 05:59 UTC as the previous winter day", () => {
    expect(
      getReminderUrgency(
        {
          completed: false,
          due_at: "2026-12-01T05:59:00Z",
        },
        NOW
      )
    ).toBe("overdue");
  });

  it("treats 06:00 UTC as winter midnight", () => {
    expect(
      getReminderUrgency(
        {
          completed: false,
          due_at: "2026-12-01T06:00:00Z",
        },
        NOW
      )
    ).toBe("today");
  });

  it("handles the spring daylight saving transition", () => {
    const now = new Date("2026-03-08T18:00:00Z");

    expect(
      getReminderUrgency(
        {
          completed: false,
          due_at: "2026-03-09T04:59:00Z",
        },
        now
      )
    ).toBe("today");

    expect(
      getReminderUrgency(
        {
          completed: false,
          due_at: "2026-03-09T05:00:00Z",
        },
        now
      )
    ).toBe("upcoming");
  });

  it("handles the fall daylight saving transition", () => {
    const now = new Date("2026-11-01T18:00:00Z");

    expect(
      getReminderUrgency(
        {
          completed: false,
          due_at: "2026-11-02T05:59:00Z",
        },
        now
      )
    ).toBe("today");

    expect(
      getReminderUrgency(
        {
          completed: false,
          due_at: "2026-11-02T06:00:00Z",
        },
        now
      )
    ).toBe("upcoming");
  });
});

describe("Reminder sorting", () => {
  it("sorts pending reminders before completed reminders", () => {
    const records = [
      {
        id: 1,
        completed: true,
        due_at: "2026-11-01T15:00:00Z",
      },
      {
        id: 2,
        completed: false,
        due_at: "2026-12-02T15:00:00Z",
      },
      {
        id: 3,
        completed: false,
        due_at: "2026-12-01T15:00:00Z",
      },
    ];

    expect(
      sortFollowUps(records).map((item) => item.id)
    ).toEqual([3, 2, 1]);
  });

  it("uses ID to break due-date ties", () => {
    const records = [
      {
        id: 2,
        completed: false,
        due_at: "2026-12-01T15:00:00Z",
      },
      {
        id: 1,
        completed: false,
        due_at: "2026-12-01T15:00:00Z",
      },
    ];

    expect(
      sortFollowUps(records).map((item) => item.id)
    ).toEqual([1, 2]);
  });

  it("does not mutate the original array", () => {
    const records = [
      {
        id: 2,
        completed: false,
        due_at: "2026-12-02T15:00:00Z",
      },
      {
        id: 1,
        completed: false,
        due_at: "2026-12-01T15:00:00Z",
      },
    ];

    sortFollowUps(records);

    expect(
      records.map((item) => item.id)
    ).toEqual([2, 1]);
  });
});

describe("Local date input formatting", () => {
  it("returns an empty value for missing dates", () => {
    expect(toLocalDateTimeInput(null)).toBe("");
  });

  it("preserves the instant through a local-time round trip", () => {
    const original = "2026-12-01T15:00:00.000Z";

    const local = toLocalDateTimeInput(original);

    expect(
      new Date(local).toISOString()
    ).toBe(original);
  });
});