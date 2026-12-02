// @vitest-environment jsdom

import "../setup";

import { describe, it, expect } from "vitest";

import {
  render,
  screen,
  within,
} from "@testing-library/react";

import userEvent from "@testing-library/user-event";

import PerformanceComparison
  from "../../components/analytics/PerformanceComparison";

const groups = [
  {
    name: "Data Analyst",
    company_id: null,
    total_applications: 20,
    responded_applications: 14,
    interviewed_applications: 8,
    offered_applications: 3,
    accepted_applications: 1,
    response_rate: 70,
    interview_rate: 40,
    offer_rate: 15,
    acceptance_rate: 5,
    small_sample: false,
  },
  {
    name: "AI Engineer",
    company_id: null,
    total_applications: 3,
    responded_applications: 2,
    interviewed_applications: 2,
    offered_applications: 1,
    accepted_applications: 0,
    response_rate: 66.7,
    interview_rate: 66.7,
    offer_rate: 33.3,
    acceptance_rate: 0,
    small_sample: true,
  },
];

function renderComparison() {
  return render(
    <PerformanceComparison
      title="Job category performance"
      description="Compare historical outcomes."
      groupLabel="Category"
      query={{
        isPending: false,
        isLoading: false,
        isError: false,
        isSuccess: true,

        data: {
          groups,
          total_applications: 23,
        },
      }}
    />
  );
}

describe("PerformanceComparison", () => {
  it("displays small-sample warnings", () => {
    renderComparison();

    expect(
      screen.getByText("Small sample")
    ).toBeInTheDocument();

    expect(
      screen.getByText("Limited")
    ).toBeInTheDocument();
  });

  it("filters groups by search text", async () => {
    const user = userEvent.setup();

    renderComparison();

    await user.type(
      screen.getByRole("textbox", {
        name: /search category/i,
      }),
      "AI Engineer"
    );

    const table = screen.getByRole("table");

    expect(
      within(table).getByRole("rowheader", {
        name: "AI Engineer",
      })
    ).toBeInTheDocument();

    expect(
      within(table).queryByRole("rowheader", {
        name: "Data Analyst",
      })
    ).not.toBeInTheDocument();
  });

  it("changes the displayed performance metric", async () => {
    const user = userEvent.setup();

    renderComparison();

    await user.selectOptions(
      screen.getByRole("combobox", {
        name: /performance metric/i,
      }),
      "offer_rate"
    );

    const table = screen.getByRole("table");

    expect(
      within(table).getByRole("columnheader", {
        name: "Offer rate",
      })
    ).toBeInTheDocument();

    expect(
      within(table).getByRole("cell", {
        name: "15.0%",
      })
    ).toBeInTheDocument();
  });

  it("sorts groups by the selected outcome rate", async () => {
    const user = userEvent.setup();

    renderComparison();

    const table = screen.getByRole("table");

    expect(
      within(table).getAllByRole("rowheader")[0]
    ).toHaveTextContent("Data Analyst");

    await user.selectOptions(
      screen.getByRole("combobox", {
        name: /sort by/i,
      }),
      "rate"
    );

    expect(
      within(table).getAllByRole("rowheader")[0]
    ).toHaveTextContent("AI Engineer");
  });
});