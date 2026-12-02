import {
  beforeAll,
  afterAll,
  afterEach,
} from "vitest";

import { setupServer } from "msw/node";

import apiClient from "../../api/client";

export const API_BASE =
  "http://careeriq.test/api/v1";

export const server = setupServer();

const originalBaseURL =
  apiClient.defaults.baseURL;

beforeAll(() => {
  server.listen({
    onUnhandledRequest: "error",
  });

  apiClient.defaults.baseURL = API_BASE;
});

afterEach(() => {
  server.resetHandlers();
});

afterAll(() => {
  server.close();

  apiClient.defaults.baseURL = originalBaseURL;
});