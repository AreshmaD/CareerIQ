import { useRef, useState } from "react";

import {
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import {
  uploadResume,
  extractResume,
  analyzeResume,
} from "../../api/resumeManagement";


function getErrorMessage(error) {
  const detail = error?.response?.data?.detail;

  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    return detail
      .map((item) => item.msg)
      .filter(Boolean)
      .join("; ");
  }

  if (
    error?.code === "ECONNABORTED" ||
    error?.code === "ETIMEDOUT"
  ) {
    return (
      "The request timed out. Processing may still " +
      "be running. Refresh the page before retrying."
    );
  }

  return (
    detail?.message ||
    error?.message ||
    "Something went wrong."
  );
}


// ================================================
// 1. RESUME UPLOAD
// ================================================

export function ResumeUpload() {
  const queryClient = useQueryClient();

  const fileInputRef = useRef(null);

  const [file, setFile] = useState(null);

  const [validationError, setValidationError] =
    useState("");

  const uploadMutation = useMutation({
    mutationFn: uploadResume,

    retry: false,

    onSuccess: async () => {
      setFile(null);
      setValidationError("");

      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }

      await queryClient.invalidateQueries({
        queryKey: ["resumes"],
      });
    },
  });

  function handleFileChange(event) {
    uploadMutation.reset();

    setValidationError("");

    const selectedFile =
      event.target.files?.[0] ?? null;

    if (!selectedFile) {
      setFile(null);
      return;
    }

    const extension = selectedFile.name
      .split(".")
      .pop()
      .toLowerCase();

    if (!["pdf", "docx"].includes(extension)) {
      setValidationError(
        "Please select a PDF or DOCX document."
      );

      setFile(null);

      event.target.value = "";

      return;
    }

    if (selectedFile.size === 0) {
      setValidationError(
        "The selected document is empty."
      );

      setFile(null);

      event.target.value = "";

      return;
    }

    setFile(selectedFile);
  }

  function handleSubmit(event) {
    event.preventDefault();

    if (!file || uploadMutation.isPending) {
      return;
    }

    uploadMutation.mutate(file);
  }

  return (
    <section className="resume-upload-panel">
      <div className="resume-upload-icon">
        <svg
          width="32"
          height="32"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.7"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M12 16V4" />
          <path d="m7 9 5-5 5 5" />
          <path d="M4 16v4h16v-4" />
        </svg>
      </div>

      <h2>Upload your resume</h2>

      <p>
        Add a PDF or DOCX document to create
        your professional profile.
      </p>

      <form
        className="resume-upload-form"
        onSubmit={handleSubmit}
      >
        <label
          htmlFor="resume-file"
          className="resume-detail-label"
        >
          Resume document
        </label>

        <input
          id="resume-file"
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx"
          onChange={handleFileChange}
          disabled={uploadMutation.isPending}
          className="resume-file-input"
        />

        {file && (
          <p className="resume-selected-file">
            Selected: {file.name}
          </p>
        )}

        <button
          type="submit"
          className="resume-button"
          disabled={
            !file || uploadMutation.isPending
          }
        >
          {uploadMutation.isPending
            ? "Uploading..."
            : "Upload resume"}
        </button>
      </form>

      {validationError && (
        <div className="resume-alert" role="alert">
          {validationError}
        </div>
      )}

      {uploadMutation.isError && (
        <div className="resume-alert" role="alert">
          {getErrorMessage(uploadMutation.error)}
        </div>
      )}

      {uploadMutation.isSuccess && (
        <div className="resume-success-message" role="status">
          Resume uploaded successfully.
          You can now extract its text.
        </div>
      )}
    </section>
  );
}


// ================================================
// 2. EXTRACTION AND AI ANALYSIS ACTIONS
// ================================================

export function ResumeProcessingActions({
  resumeId,
}) {
  const queryClient = useQueryClient();

  const processingMutation = useMutation({
    mutationFn: async (action) => {
      if (action === "extract") {
        return extractResume(resumeId);
      }

      if (action === "analyze") {
        return analyzeResume(resumeId);
      }

      throw new Error("Unknown resume action.");
    },

    retry: false,

    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["resumes"],
        }),

        queryClient.invalidateQueries({
          queryKey: [
            "resume-readiness",
            resumeId,
          ],
        }),

        queryClient.invalidateQueries({
          queryKey: [
            "resume-extraction",
            resumeId,
          ],
        }),

        queryClient.invalidateQueries({
          queryKey: [
            "resume-profile",
            resumeId,
          ],
        }),

        queryClient.invalidateQueries({
          queryKey: ["matching-readiness"],
        }),
      ]);
    },
  });

  const isProcessing =
    processingMutation.isPending;

  const currentAction =
    processingMutation.variables;

  return (
    <section className="resume-processing-panel">
      <h4>Resume intelligence</h4>

      <p className="resume-processing-description">
        Extract the document text before
        generating an AI profile.
      </p>

      <div className="resume-processing-actions">
        <button
          type="button"
          className="resume-button resume-button-secondary"
          disabled={isProcessing}
          onClick={() =>
            processingMutation.mutate("extract")
          }
        >
          {isProcessing &&
          currentAction === "extract"
            ? "Extracting..."
            : "Extract text"}
        </button>

        <button
          type="button"
          className="resume-button"
          disabled={isProcessing}
          onClick={() =>
            processingMutation.mutate("analyze")
          }
        >
          {isProcessing &&
          currentAction === "analyze"
            ? "Analyzing..."
            : "Analyze resume"}
        </button>
      </div>

      {isProcessing && (
        <div
          className="resume-processing-message"
          role="status"
        >
          <span className="resume-spinner" />

          <span>
            {currentAction === "analyze"
              ? "Generating and verifying your AI profile..."
              : "Extracting document text..."}
          </span>
        </div>
      )}

      {processingMutation.isSuccess && (
        <div
          className="resume-success-message"
          role="status"
        >
          {currentAction === "extract"
            ? "Extraction completed. You can now analyze the resume."
            : "Analysis completed. Check the profile status above."}
        </div>
      )}

      {processingMutation.isError && (
        <div className="resume-alert" role="alert">
          {getErrorMessage(
            processingMutation.error
          )}
        </div>
      )}
    </section>
  );
}