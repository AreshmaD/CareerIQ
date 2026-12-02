import { useDroppable } from "@dnd-kit/core";

import KanbanCard from "./KanbanCard";

import {
  STATUS_COLORS,
  getAllowedTransitions,
} from "../../constants/applicationStatuses";

import { formatStatus } from "../../utils/formatters";

export default function KanbanColumn({
  status,
  applications,
  activeApplication,
  disabled,
  onMove,
}) {
  const { setNodeRef, isOver } = useDroppable({
    id: `status:${status}`,

    data: {
      status,
    },

    disabled,
  });

  const isAllowed =
    activeApplication &&
    getAllowedTransitions(
      activeApplication.status
    ).includes(status);

  const isSameStatus =
    activeApplication?.status === status;

  let dropClass = "";

  if (activeApplication && !isSameStatus) {
    if (isAllowed) {
      dropClass = isOver
        ? "drop-active"
        : "drop-allowed";
    } else {
      dropClass = "drop-invalid";
    }
  }

  return (
    <section
      ref={setNodeRef}
      className={`kanban-column ${dropClass}`}
      aria-label={`${formatStatus(status)} applications`}
    >
      <div className="kanban-column-header">
        <span
          className="kanban-status-dot"
          style={{
            backgroundColor: STATUS_COLORS[status],
          }}
        />

        <h2>{formatStatus(status)}</h2>

        <span className="kanban-count">
          {applications.length}
        </span>
      </div>

      <div className="kanban-column-body">
        {applications.map((application) => (
          <KanbanCard
            key={application.id}
            application={application}
            disabled={disabled}
            onMove={onMove}
          />
        ))}

        {applications.length === 0 && (
          <div className="kanban-empty">
            {isOver && isAllowed
              ? "Drop application here"
              : "No applications"}
          </div>
        )}
      </div>
    </section>
  );
}