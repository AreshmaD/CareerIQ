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

import ApplicationCard
  from "../../components/applications/ApplicationCard";

import {
  useUpdateApplication,
  useApplicationWritePending,
} from "../../hooks/useApplications";

vi.mock("../../hooks/useApplications", () => ({
  useUpdateApplication: vi.fn(),
  useApplicationWritePending: vi.fn(),
}));

const mutate = vi.fn();

const application = {
  id: 51,
  job_id: 101,
  status: "applied",
  priority: "medium",
  resume_version: "Data Analyst v2",
  applied_at: "2026-12-01T15:00:00Z",
  notes: "Applied through company website",

  job: {
    id: 101,
    title: "Associate Data Analyst",

    company: {
      id: 1,
      name: "Demo Analytics Company",
    },
  },
};

function renderCard(overrides = {}) {
  return render(
    <MemoryRouter>
      <ApplicationCard
        application={{
          ...application,
          ...overrides,
        }}
      />
    </MemoryRouter>
  );
}

beforeEach(() => {
  useUpdateApplication.mockReturnValue({
    mutate,
    isPending: false,
    isError: false,
  });

  useApplicationWritePending.mockReturnValue(false);
});

describe("ApplicationCard", () => {
  it("displays application information", () => {
    renderCard();

    expect(
      screen.getByRole("heading", {
        name: "Associate Data Analyst",
      })
    ).toBeInTheDocument();

    expect(
      screen.getByRole("combobox", { name: /status/i })
    ).toHaveValue("applied");
  });

  it("requests a valid status update", async () => {
    const user = userEvent.setup();

    renderCard();

    await user.selectOptions(
      screen.getByRole("combobox", {
        name: /status/i,
      }),
      "interview"
    );

    expect(mutate).toHaveBeenCalledWith({
      id: 51,
      payload: {
        status: "interview",
      },
    });
  });

  it("requests a priority update", async () => {
    const user = userEvent.setup();

    renderCard();

    await user.selectOptions(
      screen.getByRole("combobox", {
        name: /priority/i,
      }),
      "high"
    );

    expect(mutate).toHaveBeenCalledWith({
      id: 51,
      payload: {
        priority: "high",
      },
    });
  });

  it("does not save when terminal confirmation is cancelled", async () => {
    const user = userEvent.setup();

    const confirm = vi
      .spyOn(window, "confirm")
      .mockReturnValue(false);

    renderCard();

    await user.selectOptions(
      screen.getByRole("combobox", {
        name: /status/i,
      }),
      "rejected"
    );

    expect(confirm).toHaveBeenCalledTimes(1);
    expect(mutate).not.toHaveBeenCalled();
  });

  it("disables controls during a pending write", () => {
    useApplicationWritePending.mockReturnValue(true);

    renderCard();

    expect(
      screen.getByRole("combobox", { name: /status/i })
    ).toBeDisabled();

    expect(
      screen.getByRole("combobox", { name: /priority/i })
    ).toBeDisabled();
  });

  it("prevents terminal applications from reopening", () => {
    renderCard({
      status: "accepted",
    });

    expect(
      screen.getByRole("combobox", { name: /status/i })
    ).toBeDisabled();

    expect(
      screen.getByRole("combobox", { name: /priority/i })
    ).not.toBeDisabled();
  });
});