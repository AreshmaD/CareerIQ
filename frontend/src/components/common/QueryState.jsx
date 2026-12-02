import {
  AlertCircle,
  LoaderCircle,
} from "lucide-react";

import { getApiErrorMessage } from "../../utils/apiError";

export default function QueryState({
  query,
  children,
}) {
  if (query.isPending) {
    return (
      <div className="empty-state" role="status">
        <LoaderCircle size={26} className="spin" />
        <p>Loading data...</p>
      </div>
    );
  }

  return (
    <>
      {query.isError && (
        <div className="query-error" role="alert">
          <AlertCircle size={20} />

          <p>
            {getApiErrorMessage(query.error)}
          </p>

          {query.data && (
            <p>Showing previously loaded data.</p>
          )}

          <button
            type="button"
            className="button button-secondary"
            disabled={query.isFetching}
            onClick={() => query.refetch()}
          >
            Try again
          </button>
        </div>
      )}

      {query.data && children}
    </>
  );
}