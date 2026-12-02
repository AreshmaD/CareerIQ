// @vitest-environment jsdom

import "../setup";

import {
  describe,
  it,
  expect,
  vi,
} from "vitest";

import {
  renderHook,
  act,
  waitFor,
} from "@testing-library/react";

import { http, HttpResponse } from "msw";

import { server, API_BASE } from "../mocks/server";

import { demoApplication } from "../mocks/fixtures";

import {
  createQueryHarness,
} from "../mocks/queryHarness";

import {
  applicationKeys,
  useApplications,
  useApplicationEvents,
  useCreateApplication,
  useUpdateApplication,
} from "../../hooks/useApplications";

import { useOverview } from "../../hooks/useAnalytics";

describe("Application workflow integration", () => {
  it("creates an application and updates the cached list", async () => {
    let records = [demoApplication];

    const createRequest = vi.fn();

    server.use(
      http.get(
        `${API_BASE}/applications/`,
        () => HttpResponse.json(records)
      ),

      http.post(
        `${API_BASE}/applications/`,
        async ({ request }) => {
          const body = await request.json();

          createRequest(body);

          const created = {
            ...demoApplication,
            ...body,
            id: 52,
            status: "applied",

            job: {
              ...demoApplication.job,
              id: body.job_id,
            },
          };

          records = [...records, created];

          return HttpResponse.json(
            created,
            { status: 201 }
          );
        }
      )
    );

    const { wrapper, client } =
      createQueryHarness();

    const { result } = renderHook(
      () => ({
        list: useApplications(),
        create: useCreateApplication(),
      }),
      { wrapper }
    );

    await waitFor(() => {
      expect(
        result.current.list.isSuccess
      ).toBe(true);
    });

    await act(async () => {
      await result.current.create.mutateAsync({
        job_id: 102,
        priority: "high",
        resume_version: "Analytics Test v1",
      });
    });

    expect(createRequest).toHaveBeenCalledWith({
      job_id: 102,
      priority: "high",
      resume_version: "Analytics Test v1",
    });

    await waitFor(() => {
      expect(
        result.current.list.data
      ).toHaveLength(2);
    });

    expect(
      client.getQueryData(
        applicationKeys.detail(52)
      )
    ).toMatchObject({
      id: 52,
      status: "applied",
      priority: "high",
    });
  });

  it("synchronizes status, history and analytics", async () => {
    let application = { ...demoApplication };

    let events = [
      {
        id: 1,
        application_id: 51,
        old_status: null,
        new_status: "applied",
        event_at: "2026-12-01T15:00:00Z",
        source: "manual",
      },
    ];

    const patchRequest = vi.fn();

    server.use(
      http.get(
        `${API_BASE}/applications/`,
        () => HttpResponse.json([application])
      ),

      http.get(
        `${API_BASE}/applications/51/events`,
        () => HttpResponse.json(events)
      ),

      http.get(
        `${API_BASE}/analytics/overview`,
        () =>
          HttpResponse.json({
            total_applications: 1,

            interviewed_applications:
              events.some(
                (event) =>
                  event.new_status === "interview"
              )
                ? 1
                : 0,
          })
      ),

      http.patch(
        `${API_BASE}/applications/51`,
        async ({ request }) => {
          const body = await request.json();

          patchRequest(body);

          const oldStatus = application.status;

          application = {
            ...application,
            ...body,
          };

          events = [
            ...events,
            {
              id: 2,
              application_id: 51,
              old_status: oldStatus,
              new_status: body.status,
              event_at: "2026-12-02T15:00:00Z",
              source: "manual",
            },
          ];

          return HttpResponse.json(application);
        }
      )
    );

    const { wrapper, client } =
      createQueryHarness();

    const { result } = renderHook(
      () => ({
        list: useApplications(),
        history: useApplicationEvents(51),
        overview: useOverview(),
        update: useUpdateApplication(),
      }),
      { wrapper }
    );

    await waitFor(() => {
      expect(
        result.current.list.isSuccess
      ).toBe(true);

      expect(
        result.current.history.data
      ).toHaveLength(1);

      expect(
        result.current.overview.data
          ?.interviewed_applications
      ).toBe(0);
    });

    await act(async () => {
      await result.current.update.mutateAsync({
        id: 51,
        payload: {
          status: "interview",
        },
      });
    });

    expect(patchRequest).toHaveBeenCalledWith({
      status: "interview",
    });

    await waitFor(() => {
      expect(
        result.current.list.data[0].status
      ).toBe("interview");

      expect(
        result.current.history.data
      ).toHaveLength(2);

      expect(
        result.current.overview.data
          .interviewed_applications
      ).toBe(1);
    });

    expect(
      result.current.history.data[1]
    ).toMatchObject({
      old_status: "applied",
      new_status: "interview",
    });

    expect(
      client.getQueryData(
        applicationKeys.detail(51)
      ).status
    ).toBe("interview");
  });

  it("preserves the existing status after a rejected update", async () => {
    const patchRequest = vi.fn();

    server.use(
      http.get(
        `${API_BASE}/applications/`,
        () =>
          HttpResponse.json([demoApplication])
      ),

      http.patch(
        `${API_BASE}/applications/51`,
        async ({ request }) => {
          patchRequest(await request.json());

          return HttpResponse.json(
            {
              detail: "Invalid status transition.",
            },
            { status: 409 }
          );
        }
      )
    );

    const { wrapper } = createQueryHarness();

    const { result } = renderHook(
      () => ({
        list: useApplications(),
        update: useUpdateApplication(),
      }),
      { wrapper }
    );

    await waitFor(() => {
      expect(
        result.current.list.isSuccess
      ).toBe(true);
    });

    await act(async () => {
      await expect(
        result.current.update.mutateAsync({
          id: 51,

          payload: {
            status: "accepted",
          },
        })
      ).rejects.toMatchObject({
        response: {
          status: 409,
        },
      });
    });

    await waitFor(() => {
      expect(
        result.current.update.isError
      ).toBe(true);

      expect(
        result.current.list.data[0].status
      ).toBe("applied");
    });

    expect(patchRequest).toHaveBeenCalledTimes(1);
  });
});