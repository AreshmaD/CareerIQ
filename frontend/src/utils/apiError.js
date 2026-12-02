export function getApiErrorMessage(error) {
  if (!error) {
    return "An unexpected error occurred.";
  }

  if (
    error.code === "ECONNABORTED" ||
    error.code === "ETIMEDOUT"
  ) {
    return "The request timed out. Please try again.";
  }

  if (error.code === "ERR_NETWORK") {
    return (
      "Unable to connect to CareerIQ. " +
      "Make sure the FastAPI backend is running."
    );
  }

  const detail = error.response?.data?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const field = item.loc?.slice(1).join(".");

        return field
          ? `${field}: ${item.msg}`
          : item.msg;
      })
      .join("; ");
  }

  const status = error.response?.status;

  if (status === 404) {
    return "The requested resource was not found.";
  }

  if (status === 409) {
    return "This record conflicts with existing data.";
  }

  if (status >= 500) {
    return "The backend encountered an error. Please try again.";
  }

  return "Unable to complete the request.";
}