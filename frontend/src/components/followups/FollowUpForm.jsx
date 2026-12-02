import {
  useCreateFollowUp,
  useUpdateFollowUp,
  useFollowUpWritePending,
} from "../../hooks/useFollowUps";

import { getApiErrorMessage } from "../../utils/apiError";

import {
  toLocalDateTimeInput,
} from "../../utils/followUpDates";

export default function FollowUpForm({
  reminder,
  applications,
  defaultApplicationId,
  applicationsReady,
  onCancel,
  onSaved,
}) {
  const createMutation = useCreateFollowUp();
  const updateMutation = useUpdateFollowUp();

  const writePending = useFollowUpWritePending();

  const editing = Boolean(reminder);

  const mutation = editing
    ? updateMutation
    : createMutation;

  function handleSubmit(event) {
    event.preventDefault();

    if (writePending) return;

    const values = new FormData(event.currentTarget);

    const task = values.get("task").trim();
    const notes = values.get("notes").trim() || null;
    const dueAt = values.get("due_at");

    const payload = {
      task,
      notes,
    };

    if (
      !editing ||
      dueAt !== toLocalDateTimeInput(reminder.due_at)
    ) {
      payload.due_at = new Date(dueAt).toISOString();
    }

    if (editing) {
      updateMutation.mutate(
        {
          id: reminder.id,
          payload,
        },
        {
          onSuccess: onSaved,
        }
      );
    } else {
      createMutation.mutate(
        {
          ...payload,
          application_id: Number(
            values.get("application_id")
          ),
        },
        {
          onSuccess: onSaved,
        }
      );
    }
  }

  const selectedApplication = applications.find(
    (item) => item.id === reminder?.application_id
  );

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>
            {editing ? "Edit reminder" : "Add reminder"}
          </h2>

          <p>
            Schedule your next job search activity.
          </p>
        </div>
      </div>

      <form
        className="catalog-form"
        onSubmit={handleSubmit}
      >
        <fieldset
          className="reminder-fieldset"
          disabled={writePending}
        >
          <div className="form-grid">
            <label className="form-field full-width">
              Application *

              {editing ? (
                <input
                  readOnly
                  value={
                    selectedApplication
                      ? `${selectedApplication.job?.title} — ${selectedApplication.job?.company?.name}`
                      : `Application #${reminder.application_id}`
                  }
                />
              ) : (
                <select
                  name="application_id"
                  defaultValue={
                    defaultApplicationId || ""
                  }
                  required
                >
                  <option value="">
                    Select application
                  </option>

                  {applications.map((item) => (
                    <option
                      key={item.id}
                      value={item.id}
                    >
                      {item.job?.title || "Application"}
                      {" — "}
                      {item.job?.company?.name || "Unknown company"}
                    </option>
                  ))}
                </select>
              )}
            </label>

            <label className="form-field full-width">
              Task *

              <input
                name="task"
                defaultValue={reminder?.task || ""}
                placeholder="e.g. Follow up with recruiter"
                required
                maxLength={300}
              />
            </label>

            <label className="form-field full-width">
              Due date and time *

              <input
                type="datetime-local"
                name="due_at"
                defaultValue={
                  toLocalDateTimeInput(reminder?.due_at)
                }
                required
              />

              <small>
                Enter the time using your device's
                local timezone.
              </small>
            </label>

            <label className="form-field full-width">
              Notes

              <textarea
                name="notes"
                rows={4}
                defaultValue={reminder?.notes || ""}
                placeholder="Additional information..."
              />
            </label>
          </div>
        </fieldset>

        {mutation.isError && (
          <p className="form-error" role="alert">
            {getApiErrorMessage(mutation.error)}
          </p>
        )}

        <div className="form-actions">
          <button
            type="button"
            className="button button-secondary"
            disabled={writePending}
            onClick={onCancel}
          >
            Cancel
          </button>

          <button
            type="submit"
            className="button button-primary"
            disabled={
              writePending ||
              (!editing && !applicationsReady)
            }
          >
            {mutation.isPending
              ? "Saving..."
              : "Save reminder"}
          </button>
        </div>
      </form>
    </section>
  );
}