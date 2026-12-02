import { describe, it, expect } from "vitest";

import {
  getApiErrorMessage,
} from "../../utils/apiError";

describe("API error handling", () => {
  it("handles missing errors", () => {
    expect(
      getApiErrorMessage(null)
    ).toBe("An unexpected error occurred.");
  });

  it("handles network failures", () => {
    expect(
      getApiErrorMessage({
        code: "ERR_NETWORK",
      })
    ).toContain("FastAPI backend");
  });

  it.each([
    "ECONNABORTED",
    "ETIMEDOUT",
  ])("handles timeout error %s", (code) => {
    expect(
      getApiErrorMessage({ code })
    ).toBe(
      "The request timed out. Please try again."
    );
  });

  it("displays a backend validation message", () => {
    expect(
      getApiErrorMessage({
        response: {
          status: 409,
          data: {
            detail: "Application already exists.",
          },
        },
      })
    ).toBe("Application already exists.");
  });

  it("formats FastAPI field validation errors", () => {
    const error = {
      response: {
        status: 422,
        data: {
          detail: [
            {
              loc: ["body", "title"],
              msg: "Field required",
            },
          ],
        },
      },
    };

    expect(
      getApiErrorMessage(error)
    ).toBe("title: Field required");
  });

  it("handles missing resources", () => {
    expect(
      getApiErrorMessage({
        response: {
          status: 404,
        },
      })
    ).toBe(
      "The requested resource was not found."
    );
  });

  it("handles conflicts", () => {
    expect(
      getApiErrorMessage({
        response: {
          status: 409,
        },
      })
    ).toBe(
      "This record conflicts with existing data."
    );
  });

  it("handles internal server errors", () => {
    expect(
      getApiErrorMessage({
        response: {
          status: 500,
        },
      })
    ).toContain("backend encountered an error");
  });

  it("handles unexpected errors", () => {
    expect(
      getApiErrorMessage({})
    ).toBe("Unable to complete the request.");
  });
});