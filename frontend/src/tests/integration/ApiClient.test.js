import {
  describe,
  it,
  expect,
  vi,
} from "vitest";

import { http, HttpResponse } from "msw";

import { server, API_BASE } from "../mocks/server";

import { demoApplication } from "../mocks/fixtures";

import { applicationsApi } from "../../api/applications";

describe("Application API integration", () => {
  it("retrieves applications across multiple pages", async () => {
    const records = Array.from(
      { length: 51 },
      (_, index) => ({
        ...demoApplication,
        id: index + 1,
      })
    );

    const requests = vi.fn();

    server.use(
      http.get(
        `${API_BASE}/applications/`,
        ({ request }) => {
          const url = new URL(request.url);

          const skip = Number(
            url.searchParams.get("skip") || 0
          );

          const limit = Number(
            url.searchParams.get("limit") || 50
          );

          requests({ skip, limit });

          return HttpResponse.json(
            records.slice(skip, skip + limit)
          );
        }
      )
    );

    const result =
      await applicationsApi.getAllApplications();

    expect(result).toHaveLength(51);

    expect(requests).toHaveBeenCalledTimes(2);

    expect(requests).toHaveBeenNthCalledWith(
      1,
      { skip: 0, limit: 50 }
    );

    expect(requests).toHaveBeenNthCalledWith(
      2,
      { skip: 50, limit: 50 }
    );

    expect(result[50].id).toBe(51);
  });

  it("preserves backend HTTP error details", async () => {
    server.use(
      http.get(
        `${API_BASE}/applications/999`,
        () =>
          HttpResponse.json(
            { detail: "Application not found." },
            { status: 404 }
          )
      )
    );

    await expect(
      applicationsApi.getApplication(999)
    ).rejects.toMatchObject({
      response: {
        status: 404,

        data: {
          detail: "Application not found.",
        },
      },
    });
  });

  it("handles a network connection failure", async () => {
    server.use(
      http.get(
        `${API_BASE}/applications/`,
        () => HttpResponse.error()
      )
    );

    const error = await applicationsApi
      .getAllApplications()
      .catch((error) => error);

    expect(error).toBeInstanceOf(Error);
    expect(error.isAxiosError).toBe(true);
    expect(error.response).toBeUndefined();
  });
});