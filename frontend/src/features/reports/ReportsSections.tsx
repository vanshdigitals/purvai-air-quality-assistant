import type { BackupItem, ImportDryRunResponse } from "../../lib/api";

export function ExportReportsCard({
  onReportDownload,
  onJsonExport,
}: {
  onReportDownload: (format: "pdf" | "csv") => void;
  onJsonExport: () => void;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
      <h2 className="text-base font-semibold">Export reports (7 days)</h2>
      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          onClick={() => onReportDownload("pdf")}
          className="rounded px-4 py-2 text-sm font-medium purvai-btn-primary"
        >
          Download PDF
        </button>
        <button
          type="button"
          onClick={() => onReportDownload("csv")}
          className="rounded border border-border px-4 py-2 text-sm font-medium"
        >
          Download CSV
        </button>
        <button
          type="button"
          onClick={onJsonExport}
          className="rounded border border-border px-4 py-2 text-sm font-medium"
        >
          Export JSON
        </button>
      </div>
    </div>
  );
}

export function ImportBundleCard({
  dryRunPreview,
  onFileSelected,
  onConfirmImport,
  onCancelImport,
}: {
  dryRunPreview: ImportDryRunResponse | null;
  onFileSelected: (file: File | undefined) => void;
  onConfirmImport: () => void;
  onCancelImport: () => void;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
      <h2 className="text-base font-semibold">Import JSON bundle</h2>
      <label className="block text-sm">
        <span className="sr-only">Choose JSON export file</span>
        <input
          aria-label="Choose JSON export file"
          type="file"
          accept="application/json,.json"
          onChange={(e) => onFileSelected(e.target.files?.[0])}
        />
      </label>

      {dryRunPreview && (
        <div className="rounded border border-border bg-bg p-3 text-sm space-y-2">
          <div>
            Dry-run preview: {dryRunPreview.counts.members} member groups,{" "}
            {dryRunPreview.counts.locations} locations, {dryRunPreview.counts.activities}{" "}
            activities.
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={onConfirmImport}
              className="rounded px-3 py-1.5 text-sm font-medium purvai-btn-primary"
            >
              Confirm replace import
            </button>
            <button
              type="button"
              onClick={onCancelImport}
              className="rounded border border-border px-3 py-1.5 text-sm"
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export function BackupsCard({
  backups,
  isCreating,
  onCreateBackup,
  onRestoreBackup,
}: {
  backups: BackupItem[];
  isCreating: boolean;
  onCreateBackup: () => void;
  onRestoreBackup: (filename: string) => void;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-semibold">Local SQLite backups</h2>
        <button
          type="button"
          onClick={onCreateBackup}
          disabled={isCreating}
          className="rounded border border-border px-3 py-1.5 text-sm font-medium"
        >
          {isCreating ? "Creating..." : "Create backup"}
        </button>
      </div>
      {backups.length === 0 ? (
        <p className="text-sm text-text-2">No local backups yet.</p>
      ) : (
        <ul className="space-y-2 text-sm">
          {backups.map((b) => (
            <li
              key={b.filename}
              className="flex items-center justify-between rounded border border-border px-3 py-2"
            >
              <span>{b.filename}</span>
              <button
                type="button"
                onClick={() => onRestoreBackup(b.filename)}
                className="underline"
              >
                Restore
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function ClearDataCard({
  confirmClear,
  clearConfirmText,
  isClearing,
  onStartConfirm,
  onCancelConfirm,
  onChangeConfirmText,
  onConfirmClear,
}: {
  confirmClear: boolean;
  clearConfirmText: string;
  isClearing: boolean;
  onStartConfirm: () => void;
  onCancelConfirm: () => void;
  onChangeConfirmText: (val: string) => void;
  onConfirmClear: () => void;
}) {
  return (
    <div className="rounded-lg border border-danger bg-surface p-4 space-y-3">
      <h2 className="text-base font-semibold text-danger">Clear all data</h2>
      {confirmClear ? (
        <div className="space-y-3">
          <label className="block text-sm">
            <span>Type DELETE to confirm</span>
            <input
              aria-label="Type DELETE to confirm"
              type="text"
              value={clearConfirmText}
              onChange={(e) => onChangeConfirmText(e.target.value)}
              className="mt-1 block rounded border border-border bg-bg px-3 py-1.5"
            />
          </label>
          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={clearConfirmText !== "DELETE" || isClearing}
              onClick={onConfirmClear}
              className="purvai-btn purvai-btn-danger rounded px-4 py-2 text-sm font-medium disabled:opacity-50"
            >
              Confirm delete all data
            </button>
            <button
              type="button"
              onClick={onCancelConfirm}
              className="rounded border border-border px-3 py-2 text-sm"
            >
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <button
          type="button"
          onClick={onStartConfirm}
          className="rounded border border-danger px-4 py-2 text-sm font-medium text-danger"
        >
          Delete all household data
        </button>
      )}
    </div>
  );
}
