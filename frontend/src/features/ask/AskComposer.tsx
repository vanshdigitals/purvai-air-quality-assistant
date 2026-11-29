import { AlertCircle, RefreshCw, Send } from "lucide-react";
import { useRef, type KeyboardEvent, type RefObject } from "react";

import { useDialogFocusTrap } from "../../lib/modalFocus";

export function AskErrorBanner({
  errorText,
  lastFailedMessage,
  onRetry,
}: {
  errorText: string;
  lastFailedMessage: string | null;
  onRetry: (msg: string) => void;
}) {
  return (
    <div
      role="alert"
      aria-live="assertive"
      className="purvai-card flex flex-wrap items-center justify-between gap-3 border-danger bg-danger-tint p-4 text-sm text-danger"
    >
      <div className="flex items-center gap-2">
        <AlertCircle size={18} className="shrink-0" aria-hidden />
        <span>{errorText}</span>
      </div>
      {lastFailedMessage && (
        <button
          type="button"
          onClick={() => onRetry(lastFailedMessage)}
          className="purvai-btn purvai-btn-tertiary"
        >
          <RefreshCw size={16} aria-hidden />
          <span>Retry</span>
        </button>
      )}
    </div>
  );
}

export function AskComposer({
  draft,
  canSend,
  composerRef,
  onDraftChange,
  onKeyDown,
  onSubmit,
}: {
  draft: string;
  canSend: boolean;
  composerRef: RefObject<HTMLTextAreaElement | null>;
  onDraftChange: (value: string) => void;
  onKeyDown: (event: KeyboardEvent<HTMLTextAreaElement>) => void;
  onSubmit: () => void;
}) {
  const charCount = draft.length;
  const overLimit = charCount > 500;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit();
      }}
      className="purvai-card space-y-3 p-5"
    >
      <div className="flex items-center justify-between gap-2">
        <label htmlFor="ask-composer" className="text-sm font-medium text-text">
          Ask a question
        </label>
        <span
          className={`tabular-data text-xs ${overLimit ? "font-semibold text-danger" : "text-muted"}`}
        >
          {charCount}/500
        </span>
      </div>

      <textarea
        ref={composerRef}
        id="ask-composer"
        rows={3}
        value={draft}
        onChange={(e) => onDraftChange(e.target.value)}
        onKeyDown={onKeyDown}
        placeholder="Ask about outdoor play, windows, exercise, or masks..."
        aria-describedby={overLimit ? "ask-limit-error" : "ask-disclaimer"}
        className={`w-full rounded-[6px] border bg-surface p-3 text-base text-text ${
          overLimit ? "border-danger" : "border-input-border"
        }`}
      />

      {overLimit && (
        <p id="ask-limit-error" className="text-xs text-danger">
          Questions must be 500 characters or fewer.
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p id="ask-disclaimer" className="text-xs text-muted">
          Purvai gives general guidance, not medical advice.
        </p>
        <button type="submit" disabled={!canSend} className="purvai-btn purvai-btn-primary">
          <Send size={16} aria-hidden />
          <span>Send</span>
        </button>
      </div>
    </form>
  );
}

export function AskDeleteDialog({
  open,
  isPending,
  returnFocusRef,
  onClose,
  onConfirm,
}: {
  open: boolean;
  isPending: boolean;
  returnFocusRef: RefObject<HTMLButtonElement | null>;
  onClose: () => void;
  onConfirm: () => void;
}) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const cancelBtnRef = useRef<HTMLButtonElement>(null);
  useDialogFocusTrap({
    open,
    dialogRef,
    initialFocusRef: cancelBtnRef,
    returnFocusRef,
    onClose,
  });

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-history-title"
        className="purvai-card w-full max-w-[440px] space-y-4 bg-surface p-6"
      >
        <h2 id="delete-history-title" className="text-lg font-semibold text-text">
          Delete saved chat history?
        </h2>
        <p className="text-sm text-text-2">
          This removes all saved Ask Purvai questions and replies from your device database.
        </p>
        <div className="flex flex-wrap justify-end gap-3 pt-2">
          <button
            ref={cancelBtnRef}
            type="button"
            onClick={onClose}
            className="purvai-btn purvai-btn-tertiary"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={isPending}
            onClick={onConfirm}
            className="purvai-btn purvai-btn-danger"
          >
            Delete
          </button>
        </div>
      </div>
    </div>
  );
}
