import { useState } from "react";
import { createPortal } from "react-dom";

import {
  DndContext,
  DragOverlay,
  PointerSensor,
  KeyboardSensor,
  useSensor,
  useSensors,
  pointerWithin,
  rectIntersection,
} from "@dnd-kit/core";

import {
  AlertCircle,
  LoaderCircle,
  Info,
} from "lucide-react";

import KanbanColumn from "./KanbanColumn";

import {
  KanbanCardContent,
} from "./KanbanCard";

import {
  APPLICATION_STATUSES,
  ACTIVE_STATUSES,
  getAllowedTransitions,
} from "../../constants/applicationStatuses";

import { useUpdateApplication } from "../../hooks/useApplications";

import { getApiErrorMessage } from "../../utils/apiError";
import { formatStatus } from "../../utils/formatters";

import "../../styles/kanban.css";

function detectCollision(args) {
  return args.pointerCoordinates
    ? pointerWithin(args)
    : rectIntersection(args);
}

export default function KanbanBoard({ applications }) {
  const [activeId, setActiveId] = useState(null);
  const [message, setMessage] = useState(null);

  const mutation = useUpdateApplication();

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: {
        distance: 8,
      },
    }),

    useSensor(KeyboardSensor)
  );

  const activeApplication = applications.find(
    (application) => application.id === activeId
  );

  async function moveApplication(id, nextStatus) {
    if (mutation.isPending) return;

    const application = applications.find(
      (item) => item.id === id
    );

    if (!application) return;

    if (application.status === nextStatus) return;

    const allowedStatuses = getAllowedTransitions(
      application.status
    );

    if (!allowedStatuses.includes(nextStatus)) {
      setMessage({
        type: "error",

        text:
          `Cannot move from ` +
          `${formatStatus(application.status)} to ` +
          `${formatStatus(nextStatus)}.`,
      });

      return;
    }

    // Terminal statuses cannot be reopened under
    // the current backend transition rules.

    if (!ACTIVE_STATUSES.includes(nextStatus)) {
      const confirmed = window.confirm(
        `Move this application to ` +
        `${formatStatus(nextStatus)}? ` +
        `This status cannot be reopened.`
      );

      if (!confirmed) return;
    }

    setMessage(null);

    try {
      await mutation.mutateAsync({
        id,

        payload: {
          status: nextStatus,
        },
      });

      setMessage({
        type: "success",

        text:
          `Application status saved as ` +
          `${formatStatus(nextStatus)}.`,
      });
    } catch (error) {
      setMessage({
        type: "error",
        text: getApiErrorMessage(error),
      });
    }
  }

  function handleDragStart({ active }) {
    setMessage(null);

    setActiveId(
      active.data.current?.applicationId ?? null
    );
  }

  function handleDragCancel() {
    setActiveId(null);
  }

  function handleDragEnd({ active, over }) {
    setActiveId(null);

    if (!over) return;

    const applicationId =
      active.data.current?.applicationId;

    const nextStatus = over.data.current?.status;

    if (!applicationId || !nextStatus) return;

    void moveApplication(
      applicationId,
      nextStatus
    );
  }

  return (
    <div className="kanban-container">
      <div className="kanban-instructions">
        <Info size={17} />

        <p>
          Drag cards between hiring stages or use
          the Move to dropdown. Scroll horizontally
          to see every status.
        </p>
      </div>

      {mutation.isPending && (
        <div
          className="kanban-message saving"
          role="status"
        >
          <LoaderCircle size={17} className="spin" />

          Saving application status...
        </div>
      )}

      {message && (
        <div
          className={`kanban-message ${message.type}`}
          role={
            message.type === "error"
              ? "alert"
              : "status"
          }
        >
          {message.type === "error" && (
            <AlertCircle size={17} />
          )}

          {message.text}

          <button
            type="button"
            onClick={() => setMessage(null)}
            aria-label="Dismiss message"
          >
            ×
          </button>
        </div>
      )}

      <DndContext
        sensors={sensors}
        collisionDetection={detectCollision}
        onDragStart={handleDragStart}
        onDragEnd={handleDragEnd}
        onDragCancel={handleDragCancel}
      >
        <div className="kanban-board">
          {APPLICATION_STATUSES.map((status) => (
            <KanbanColumn
              key={status}
              status={status}
              applications={applications.filter(
                (application) =>
                  application.status === status
              )}
              activeApplication={activeApplication}
              disabled={mutation.isPending}
              onMove={moveApplication}
            />
          ))}
        </div>

        {createPortal(
          <DragOverlay dropAnimation={null}>
            {activeApplication && (
              <div className="kanban-card drag-overlay">
                <KanbanCardContent
                  application={activeApplication}
                />
              </div>
            )}
          </DragOverlay>,

          document.body
        )}
      </DndContext>
    </div>
  );
}