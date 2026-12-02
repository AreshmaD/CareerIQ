import { afterEach } from "vitest";

import {
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query";

const clients = new Set();

export function createQueryHarness() {
  const client = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        gcTime: Infinity,
        refetchOnWindowFocus: false,
        refetchOnReconnect: false,
      },

      mutations: {
        retry: false,
      },
    },
  });

  clients.add(client);

  function Wrapper({ children }) {
    return (
      <QueryClientProvider client={client}>
        {children}
      </QueryClientProvider>
    );
  }

  return {
    client,
    wrapper: Wrapper,
  };
}

afterEach(() => {
  for (const client of clients) {
    client.clear();
  }

  clients.clear();
});