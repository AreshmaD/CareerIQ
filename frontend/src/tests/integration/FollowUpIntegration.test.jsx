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

import { demoReminder } from "../mocks/fixtures";

import {
  createQueryHarness,
} from "../mocks/queryHarness";

import {
  useFollowUps,
  useApplicationFollowUps,
  useCreateFollowUp,
  useUpdateFollowUp,
} from "../../hooks/useFollowUps";

import {
  useFollowUpWorkload,
} from "../../hooks/useAnalytics";

describe("Follow-up workflow integration", () => {
  it("creates a reminder and synchronizes application reminders", async () => {
    let records = [demoReminder];

    const createRequest = vi.fn();

    server.use(
      http.get(
        `${API_BASE}/follow-ups/`,
        ({ request }) => {
          const url = new URL(request.url);

          const applicationId =
            url.searchParams.get("application_id");

          const filtered = applicationId
            ? records.filter(
                (item) =>
                  String(item.application_id) ===
                  applicationId
              )
            : records;

          return HttpResponse.json(filtered);
        }
      ),

      http.post(
        `${API_BASE}/follow-ups/`,
        async ({ request }) => {
          const body = await request.json();

          createRequest(body);

          const created = {
            ...body,
            id: 16,
            completed: false,
            completed_at: null,
          };

          records = [...records, created];

          return HttpResponse.json(
            created,
            { status: 201 }
          );
        }
      )
    );

    const { wrapper } = createQueryHarness();

    const { result } = renderHook(
      () => ({
        all: useFollowUps(),
        related: useApplicationFollowUps(51),
        create: useCreateFollowUp(),
      }),
      { wrapper }
    );

    await waitFor(() => {
      expect(result.current.all.data)
        .toHaveLength(1);

      expect(result.current.related.data)
        .toHaveLength(1);
    });

    const payload = {
      application_id: 51,
      task: "Prepare for interview",
      due_at: "2026-12-05T16:00:00Z",
      notes: null,
    };

    await act(async () => {
      await result.current.create.mutateAsync(
        payload
      );
    });

    expect(createRequest)
      .toHaveBeenCalledWith(payload);

    await waitFor(() => {
      expect(result.current.all.data)
        .toHaveLength(2);

      expect(result.current.related.data)
        .toHaveLength(2);
    });

    expect(
      result.current.related.data.find(
        (item) => item.id === 16
      )
    ).toMatchObject({
      task: "Prepare for interview",
      completed: false,
      application_id: 51,
    });
  });

  it("completes and reopens a reminder while refreshing analytics", async () => {
    let reminder = { ...demoReminder };

    const patchRequest = vi.fn();

    server.use(
      http.get(
        `${API_BASE}/follow-ups/`,
        () => HttpResponse.json([reminder])
      ),

      http.get(
        `${API_BASE}/analytics/follow-ups`,
        () =>
          HttpResponse.json({
            total_follow_ups: 1,

            pending:
              reminder.completed ? 0 : 1,

            completed:
              reminder.completed ? 1 : 0,

            actions:
              reminder.completed
                ? []
                : [reminder],
          })
      ),

      http.patch(
        `${API_BASE}/follow-ups/15`,
        async ({ request }) => {
          const body = await request.json();

          patchRequest(body);

          reminder = {
            ...reminder,
            ...body,

            completed_at: body.completed
              ? "2026-12-02T15:00:00Z"
              : null,
          };

          return HttpResponse.json(reminder);
        }
      )
    );

    const { wrapper } = createQueryHarness();

    const { result } = renderHook(
      () => ({
        all: useFollowUps(),
        related: useApplicationFollowUps(51),
        workload: useFollowUpWorkload(),
        update: useUpdateFollowUp(),
      }),
      { wrapper }
    );

    await waitFor(() => {
      expect(result.current.all.isSuccess)
        .toBe(true);

      expect(result.current.related.isSuccess)
        .toBe(true);

      expect(
        result.current.workload.data?.pending
      ).toBe(1);
    });

    // Mark the reminder complete.

    await act(async () => {
      await result.current.update.mutateAsync({
        id: 15,

        payload: {
          completed: true,
        },
      });
    });

    await waitFor(() => {
      expect(
        result.current.all.data[0].completed
      ).toBe(true);

      expect(
        result.current.related.data[0].completed
      ).toBe(true);

      expect(
        result.current.workload.data.pending
      ).toBe(0);

      expect(
        result.current.workload.data.completed
      ).toBe(1);
    });

    expect(
      result.current.all.data[0].completed_at
    ).toBe("2026-12-02T15:00:00Z");

    // Reopen the reminder.

    await act(async () => {
      await result.current.update.mutateAsync({
        id: 15,

        payload: {
          completed: false,
        },
      });
    });

    await waitFor(() => {
      expect(
        result.current.all.data[0].completed
      ).toBe(false);

      expect(
        result.current.related.data[0].completed
      ).toBe(false);

      expect(
        result.current.workload.data.pending
      ).toBe(1);

      expect(
        result.current.workload.data.completed
      ).toBe(0);
    });

    expect(
      result.current.all.data[0].completed_at
    ).toBeNull();

    expect(patchRequest)
      .toHaveBeenNthCalledWith(
        1,
        { completed: true }
      );

    expect(patchRequest)
      .toHaveBeenNthCalledWith(
        2,
        { completed: false }
      );
  });

  it("does not mark a reminder complete after a server error", async () => {
    const patchRequest = vi.fn();

    server.use(
      http.get(
        `${API_BASE}/follow-ups/`,
        () => HttpResponse.json([demoReminder])
      ),

      http.patch(
        `${API_BASE}/follow-ups/15`,
        async ({ request }) => {
          patchRequest(await request.json());

          return HttpResponse.json(
            {
              detail: "Internal server error.",
            },
            { status: 500 }
          );
        }
      )
    );

    const { wrapper } = createQueryHarness();

    const { result } = renderHook(
      () => ({
        all: useFollowUps(),
        update: useUpdateFollowUp(),
      }),
      { wrapper }
    );

    await waitFor(() => {
      expect(result.current.all.isSuccess)
        .toBe(true);
    });

    await act(async () => {
      await expect(
        result.current.update.mutateAsync({
          id: 15,

          payload: {
            completed: true,
          },
        })
      ).rejects.toMatchObject({
        response: {
          status: 500,
        },
      });
    });

    await waitFor(() => {
      expect(result.current.update.isError)
        .toBe(true);

      expect(
        result.current.all.data[0].completed
      ).toBe(false);
    });

    expect(patchRequest)
      .toHaveBeenCalledTimes(1);
  });
});