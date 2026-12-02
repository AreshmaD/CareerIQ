export const WORKSPACE_TIMEZONE = "America/Chicago";

export function parseUtcDate(value) {
  if (!value) return null;

  const hasTimezone =
    /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value);

  const date = new Date(
    hasTimezone ? value : `${value}Z`
  );

  return Number.isNaN(date.getTime()) ? null : date;
}

function calendarDateKey(date) {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: WORKSPACE_TIMEZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(date);

  const get = (type) =>
    parts.find((part) => part.type === type)?.value;

  return `${get("year")}-${get("month")}-${get("day")}`;
}

export function getReminderUrgency(
  reminder,
  now = new Date()
) {
  if (reminder.completed) {
    return "completed";
  }

  const due = parseUtcDate(reminder.due_at);

  if (!due) return "unknown";

  const dueDate = calendarDateKey(due);
  const today = calendarDateKey(now);

  if (dueDate < today) return "overdue";

  if (dueDate === today) return "today";

  return "upcoming";
}

export function toLocalDateTimeInput(value) {
  const date = parseUtcDate(value);

  if (!date) return "";

  const pad = (number) =>
    String(number).padStart(2, "0");

  return (
    `${date.getFullYear()}-` +
    `${pad(date.getMonth() + 1)}-` +
    `${pad(date.getDate())}T` +
    `${pad(date.getHours())}:` +
    `${pad(date.getMinutes())}`
  );
}

export function sortFollowUps(records) {
  return [...records].sort((a, b) => {
    if (a.completed !== b.completed) {
      return Number(a.completed) - Number(b.completed);
    }

    return (
      (parseUtcDate(a.due_at)?.getTime() ?? Infinity) -
        (parseUtcDate(b.due_at)?.getTime() ?? Infinity) ||
      a.id - b.id
    );
  });
}