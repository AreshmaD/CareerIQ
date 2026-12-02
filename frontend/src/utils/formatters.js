export function formatNumber(value) {
  if (value === null || value === undefined) {
    return "—";
  }

  return new Intl.NumberFormat("en-US").format(value);
}

export function formatPercentage(value) {
  if (value === null || value === undefined) {
    return "—";
  }

  return `${Number(value).toFixed(1)}%`;
}

export function formatCalendarDate(
  value,
  options = {}
) {
  if (!value) return "—";

  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    ...options,
    timeZone: "UTC",
  }).format(new Date(`${value}T00:00:00Z`));
}

export function formatDateTime(
  value,
  timeZone = "America/Chicago"
) {
  if (!value) return "—";

  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone,
  }).format(new Date(value));
}

export function formatStatus(value) {
  if (!value) return "Unknown";

  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) =>
      letter.toUpperCase()
    );
}

export function formatSalary(min, max) {
  const formatter = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  });

  if (min != null && max != null) {
    if (min === max) {
      return formatter.format(min);
    }

    return `${formatter.format(min)} – ${formatter.format(max)}`;
  }

  if (min != null) {
    return `From ${formatter.format(min)}`;
  }

  if (max != null) {
    return `Up to ${formatter.format(max)}`;
  }

  return "Salary not disclosed";
}

export function safeExternalUrl(value) {
  if (!value) return null;

  try {
    const url = new URL(value);

    if (["http:", "https:"].includes(url.protocol)) {
      return url.href;
    }

    return null;
  } catch {
    return null;
  }
}

export function formatUtcDateTime(
  value,
  timeZone = "America/Chicago"
) {
  if (!value) return "—";

  const hasTimezone =
    /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value);

  const normalized = hasTimezone
    ? value
    : `${value}Z`;

  return formatDateTime(normalized, timeZone);
}