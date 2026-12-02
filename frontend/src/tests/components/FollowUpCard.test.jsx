// @vitest-environment jsdom

import "../setup";

import {
  describe,
  it,
  expect,
  vi,
  beforeEach,
} from "vitest";

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";

import FollowUpCard
  from "../../components/followups/FollowUpCard";

import {
  useUpdateFollowUp,
  useFollowUpWritePending,
} from "../../hooks/useFollowUps";

vi.mock("../../hooks/useFollowUps", () => ({
  useUpdateFollowUp: vi.fn(),
  useFollowUpWritePending: vi.fn(),
}));

const mutate = vi.fn();

const reminder = {
  id: 15,
  application_id: 51,
  task: "Follow up with recruiter",
  due_at: "2026-12-04T16:00:00Z",
  completed: false,
  completed_at: null,
  notes: "Send a polite follow-up email",
};

const application = {
  id: 51,

  job: {
    title: "Data Analyst",

    company: {
      name: "Demo Analytics Company",
    },
  },
};

function renderReminder(overrides = {}) {
  return render(
    <MemoryRouter>
      <FollowUpCard
        reminder={{
          ...reminder,
          ...overrides,
        }}
        application={application}
        onEdit={vi.fn()}
      />
    </MemoryRouter>
  );
}

beforeEach(() => {
  useUpdateFollowUp.mockReturnValue({
    mutate,
    isPending: false,
    isError: false,
  });

  useFollowUpWritePending.mockReturnValue(false);
});

describe("FollowUpCard", () => {
  it("requests reminder completion", async () => {
    const user = userEvent.setup();

    renderReminder();

    await user.click(
      screen.getByRole("button", {
        name: /mark complete/i,
      })
    );

    expect(mutate).toHaveBeenCalledWith({
      id: 15,
      payload: {
        completed: true,
      },
    });
  });

  it("requests reopening a completed reminder", async () => {
    const user = userEvent.setup();

    renderReminder({
      completed: true,
      completed_at: "2026-12-03T15:00:00Z",
    });

    await user.click(
      screen.getByRole("button", { name: /reopen/i })
    );

    expect(mutate).toHaveBeenCalledWith({
      id: 15,
      payload: {
        completed: false,
      },
    });
  });

  it("disables reminder actions during pending writes", () => {
    useFollowUpWritePending.mockReturnValue(true);

    renderReminder();

    expect(
      screen.getByRole("button", { name: /edit/i })
    ).toBeDisabled();

    expect(
      screen.getByRole("button", {
        name: /mark complete/i,
      })
    ).toBeDisabled();
  });
});