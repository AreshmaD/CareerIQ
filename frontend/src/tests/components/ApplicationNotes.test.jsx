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

import ApplicationNotes
  from "../../components/applications/ApplicationNotes";

import {
  useUpdateApplication,
  useApplicationWritePending,
} from "../../hooks/useApplications";

vi.mock("../../hooks/useApplications", () => ({
  useUpdateApplication: vi.fn(),
  useApplicationWritePending: vi.fn(),
}));

const mutate = vi.fn();
const reset = vi.fn();

const application = {
  id: 51,
  notes: "Waiting for recruiter response",
  resume_version: "Data Analyst v2",
};

beforeEach(() => {
  useUpdateApplication.mockReturnValue({
    mutate,
    reset,
    isPending: false,
    isError: false,
  });

  useApplicationWritePending.mockReturnValue(false);
});

describe("ApplicationNotes", () => {
  it("loads existing values into the editor", async () => {
    const user = userEvent.setup();

    render(
      <ApplicationNotes application={application} />
    );

    await user.click(
      screen.getByRole("button", { name: "Edit" })
    );

    expect(
      screen.getByRole("textbox", {
        name: /resume version/i,
      })
    ).toHaveValue("Data Analyst v2");

    expect(
      screen.getByRole("textbox", {
        name: /^notes$/i,
      })
    ).toHaveValue("Waiting for recruiter response");
  });

  it("saves only the changed notes field", async () => {
    const user = userEvent.setup();

    render(
      <ApplicationNotes application={application} />
    );

    await user.click(
      screen.getByRole("button", { name: "Edit" })
    );

    const notes = screen.getByRole("textbox", {
      name: /^notes$/i,
    });

    await user.clear(notes);
    await user.type(notes, "Interview scheduled");

    await user.click(
      screen.getByRole("button", {
        name: /save changes/i,
      })
    );

    expect(mutate).toHaveBeenCalledWith(
      {
        id: 51,
        payload: {
          notes: "Interview scheduled",
        },
      },
      expect.objectContaining({
        onSuccess: expect.any(Function),
      })
    );
  });

  it("discards unsaved changes when cancelled", async () => {
    const user = userEvent.setup();

    render(
      <ApplicationNotes application={application} />
    );

    await user.click(
      screen.getByRole("button", { name: "Edit" })
    );

    const notes = screen.getByRole("textbox", {
      name: /^notes$/i,
    });

    await user.clear(notes);
    await user.type(notes, "Temporary changes");

    await user.click(
      screen.getByRole("button", { name: "Cancel" })
    );

    expect(mutate).not.toHaveBeenCalled();

    expect(
      screen.getByText("Waiting for recruiter response")
    ).toBeInTheDocument();
  });
});