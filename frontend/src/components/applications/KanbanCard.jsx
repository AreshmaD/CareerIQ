import { Link } from "react-router-dom";
import { useDraggable } from "@dnd-kit/core";

import {
  GripVertical,
  Flag,
  CalendarDays,
} from "lucide-react";

import {
  formatStatus,
  formatUtcDateTime,
} from "../../utils/formatters";

import {
  getAllowedTransitions,
} from "../../constants/applicationStatuses";

export function KanbanCardContent({ application }) {
  return (
    <>
      <h3 className="kanban-card-title">
        {application.job?.title || "Unknown job"}
      </h3>

      <p className="kanban-company">
        {application.job?.company?.name || "Unknown company"}
      </p>

      <div className="kanban-card-meta">
        <span
          className={`priority-label ${application.priority}`}
        >
          <Flag size={13} />

          {formatStatus(application.priority)} priority
        </span>

        <span className="kanban-date">
          <CalendarDays size={13} />

          {formatUtcDateTime(application.applied_at)}
        </span>
      </div>

      {application.resume_version && (
        <p className="kanban-resume">
          {application.resume_version}
        </p>
      )}
    </>
  );
}

export default function KanbanCard({
  application,
  disabled,
  onMove,
}) {
  const allowedStatuses = getAllowedTransitions(
    application.status
  );

  const canMove =
    !disabled && allowedStatuses.length > 0;

  const {
    attributes,
    listeners,
    setNodeRef,
    setActivatorNodeRef,
    isDragging,
  } = useDraggable({
    id: `application:${application.id}`,

    data: {
      applicationId: application.id,
    },

    disabled: !canMove,
  });

  return (
    <article
      ref={setNodeRef}
      className={`kanban-card ${
        isDragging ? "dragging" : ""
      }`}
    >
      <div className="kanban-card-top">
        <div className="kanban-card-content">
          <KanbanCardContent application={application} />
        </div>

        {allowedStatuses.length > 0 && (
          <button
            type="button"
            ref={setActivatorNodeRef}
            className="drag-handle"
            {...attributes}
            {...listeners}
            disabled={!canMove}
            aria-label={`Drag ${application.job?.title || "application"}`}
            title="Drag to change status"
          >
            <GripVertical size={19} />
          </button>
        )}
      </div>

      <div className="kanban-card-footer">
        {allowedStatuses.length > 0 && (
          <label className="form-field">
            Move to

            <select
              value=""
              disabled={!canMove}
              onChange={(event) => {
                if (event.target.value) {
                  onMove(
                    application.id,
                    event.target.value
                  );
                }
              }}
            >
              <option value="">Select status</option>

              {allowedStatuses.map((status) => (
                <option key={status} value={status}>
                  {formatStatus(status)}
                </option>
              ))}
            </select>
          </label>
        )}
        
        <Link
            to={`/applications/${application.id}`}
            className="text-link"
        >
            View application
        </Link>

        {application.job?.id && (
          <Link
            to={`/jobs/${application.job.id}`}
            className="text-link"
          >
            View job
          </Link>
        )}
      </div>
    </article>
  );
}