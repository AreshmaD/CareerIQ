// @vitest-environment jsdom

import "../setup";

import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import QueryState from "../../components/common/QueryState";

describe("QueryState", () => {
  it("does not display content while loading", () => {
    render(
      <QueryState
        query={{
          isPending: true,
          isLoading: true,
          isError: false,
          isFetching: true,
          data: undefined,
        }}
      >
        <p>Application records</p>
      </QueryState>
    );

    expect(
      screen.queryByText("Application records")
    ).not.toBeInTheDocument();
  });

  it("displays content after successful loading", () => {
    render(
      <QueryState
        query={{
          isPending: false,
          isLoading: false,
          isError: false,
          isSuccess: true,
          data: [],
        }}
      >
        <p>Application records</p>
      </QueryState>
    );

    expect(
      screen.getByText("Application records")
    ).toBeInTheDocument();
  });

  it("allows users to retry failed requests", async () => {
    const user = userEvent.setup();
    const refetch = vi.fn();

    render(
      <QueryState
        query={{
          isPending: false,
          isLoading: false,
          isError: true,
          error: new Error("Request failed"),
          data: undefined,
          refetch,
        }}
      >
        <p>Application records</p>
      </QueryState>
    );

    await user.click(
      screen.getByRole("button", { name: /try again/i })
    );

    expect(refetch).toHaveBeenCalledTimes(1);
  });
});