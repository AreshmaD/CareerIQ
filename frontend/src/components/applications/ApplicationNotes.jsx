import { useState } from "react";
import { Pencil } from "lucide-react";

import {
  useUpdateApplication,
  useApplicationWritePending,
} from "../../hooks/useApplications";

import { getApiErrorMessage } from "../../utils/apiError";

export default function ApplicationNotes({ application }) {
  const [draft, setDraft] = useState(null);

  const mutation = useUpdateApplication();
  const writePending = useApplicationWritePending();

  const currentNotes = application.notes ?? "";
  const currentResume = application.resume_version ?? "";

  const changedOnServer =
    draft !== null &&
    (
      draft.originalNotes !== currentNotes ||
      draft.originalResume !== currentResume
    );

  function startEditing() {
    mutation.reset();

    setDraft({
      notes: currentNotes,
      resume: currentResume,
      originalNotes: currentNotes,
      originalResume: currentResume,
    });
  }

  function handleSubmit(event) {
    event.preventDefault();

    if (!draft || writePending || changedOnServer) {
      return;
    }

    const payload = {};

    if (draft.notes.trim() !== currentNotes) {
      payload.notes = draft.notes.trim() || null;
    }

    if (draft.resume.trim() !== currentResume) {
      payload.resume_version = draft.resume.trim() || null;
    }

    if (Object.keys(payload).length === 0) {
      setDraft(null);
      return;
    }

    mutation.mutate(
      {
        id: application.id,
        payload,
      },
      {
        onSuccess: () => setDraft(null),
      }
    );
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Application notes</h2>
          <p>Keep track of important application information.</p>
        </div>

        {!draft && (
          <button
            type="button"
            className="button button-secondary"
            disabled={writePending}
            onClick={startEditing}
          >
            <Pencil size={15} />
            Edit
          </button>
        )}
      </div>

      {draft ? (
        <form
          className="catalog-form"
          onSubmit={handleSubmit}
        >
          <div className="form-grid">
            <label className="form-field full-width">
              Resume version

              <input
                value={draft.resume}
                disabled={writePending}
                onChange={(event) =>
                  setDraft((previous) => ({
                    ...previous,
                    resume: event.target.value,
                  }))
                }
                placeholder="e.g. Data Analyst v2"
              />
            </label>

            <label className="form-field full-width">
              Notes

              <textarea
                rows={7}
                value={draft.notes}
                disabled={writePending}
                onChange={(event) =>
                  setDraft((previous) => ({
                    ...previous,
                    notes: event.target.value,
                  }))
                }
              />
            </label>
          </div>

          {changedOnServer && !mutation.isPending && (
            <p className="form-error" role="alert">
              This record changed while you were editing.
              Cancel and reopen the editor to load the
              latest information.
            </p>
          )}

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
              onClick={() => setDraft(null)}
            >
              Cancel
            </button>

            <button
              type="submit"
              className="button button-primary"
              disabled={writePending || changedOnServer}
            >
              {mutation.isPending ? "Saving..." : "Save changes"}
            </button>
          </div>
        </form>
      ) : (
        <div className="notes-content">
          <span className="detail-label">Resume version</span>

          <p>
            {application.resume_version || "Not specified"}
          </p>

          <span className="detail-label">Notes</span>

          <p className="notes-text">
            {application.notes || "No notes recorded yet."}
          </p>
        </div>
      )}
    </section>
  );
}