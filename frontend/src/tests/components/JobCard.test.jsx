// @vitest-environment jsdom

import "../setup";

import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

import JobCard from "../../components/jobs/JobCard";

const job = {
  id: 101,
  title: "Associate Data Analyst",
  category: "Data Analyst",
  location: "Minneapolis, MN",
  work_type: "hybrid",
  employment_type: "full-time",
  salary_min: 65000,
  salary_max: 85000,
  is_active: true,

  company: {
    id: 1,
    name: "Demo Analytics Company",
  },
};

function renderJobCard() {
  return render(
    <MemoryRouter>
      <JobCard job={job} />
    </MemoryRouter>
  );
}

describe("JobCard", () => {
  it("displays job and company information", () => {
    renderJobCard();

    expect(
      screen.getByText("Associate Data Analyst")
    ).toBeInTheDocument();

    expect(
      screen.getByText("Demo Analytics Company")
    ).toBeInTheDocument();
  });

  it("links to the correct job details page", () => {
    renderJobCard();

    expect(
      screen.getByRole("link", {
        name: "Associate Data Analyst",
      })
    ).toHaveAttribute("href", "/jobs/101");
  });
});