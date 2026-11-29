import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import {
  HOUSEHOLD_STORAGE_KEY,
  createBackup,
  deleteAllData,
  downloadReport,
  exportData,
  fetchBackups,
  fetchHealth,
  importData,
  restoreBackup,
  type ImportDryRunResponse,
} from "../../lib/api";
import { BackupsCard, ClearDataCard, ExportReportsCard, ImportBundleCard } from "./ReportsSections";

function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function errorMessage(err: unknown, fallback: string): string {
  return err instanceof Error ? err.message : fallback;
}

function useReportFileHandlers(
  setStatusMsg: (msg: string | null) => void,
  setErrorMsg: (msg: string | null) => void
) {
  const queryClient = useQueryClient();
  const [pendingImport, setPendingImport] = useState<unknown | null>(null);
  const [dryRunPreview, setDryRunPreview] = useState<ImportDryRunResponse | null>(null);

  async function handleReportDownload(format: "pdf" | "csv") {
    try {
      setErrorMsg(null);
      triggerBlobDownload(await downloadReport(format, 7), `purvai-report-7d.${format}`);
      setStatusMsg(`${format.toUpperCase()} report downloaded.`);
    } catch (err) {
      setErrorMsg(errorMessage(err, "Download failed."));
    }
  }

  async function handleJsonExport() {
    try {
      setErrorMsg(null);
      const data = await exportData();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      triggerBlobDownload(blob, "purvai-export.json");
      setStatusMsg("JSON export downloaded.");
    } catch (err) {
      setErrorMsg(errorMessage(err, "Export failed."));
    }
  }

  async function handleFileSelected(file: File | undefined) {
    if (!file) return;
    try {
      setErrorMsg(null);
      const parsed: unknown = JSON.parse(await file.text());
      setDryRunPreview(await importData(parsed, true));
      setPendingImport(parsed);
      setStatusMsg("Dry-run check passed. Review counts below to apply.");
    } catch (err) {
      setPendingImport(null);
      setDryRunPreview(null);
      setErrorMsg(errorMessage(err, "Invalid import file."));
    }
  }

  async function handleConfirmImport() {
    if (!pendingImport) return;
    try {
      setErrorMsg(null);
      const applied = await importData(pendingImport, false);
      setPendingImport(null);
      setDryRunPreview(null);
      setStatusMsg(
        `Imported ${applied.imported.members} members, ${applied.imported.locations} locations, ${applied.imported.activities} activities.`
      );
      void queryClient.invalidateQueries();
    } catch (err) {
      setErrorMsg(errorMessage(err, "Import failed."));
    }
  }

  function clearPendingImport() {
    setPendingImport(null);
    setDryRunPreview(null);
  }

  return {
    dryRunPreview,
    handleReportDownload,
    handleJsonExport,
    handleFileSelected,
    handleConfirmImport,
    clearPendingImport,
  };
}

function useBackupAndClearMutations(
  isDemo: boolean,
  setStatusMsg: (msg: string | null) => void,
  setErrorMsg: (msg: string | null) => void
) {
  const queryClient = useQueryClient();
  const [confirmClear, setConfirmClear] = useState(false);
  const [clearConfirmText, setClearConfirmText] = useState("");

  const backupsQuery = useQuery({
    queryKey: ["db-backups"],
    queryFn: fetchBackups,
    enabled: !isDemo,
  });

  const backupMutation = useMutation({
    mutationFn: createBackup,
    onSuccess: (res) => {
      setErrorMsg(null);
      setStatusMsg(`Backup created: ${res.filename}`);
      void queryClient.invalidateQueries({ queryKey: ["db-backups"] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const restoreMutation = useMutation({
    mutationFn: (filename: string) => restoreBackup(filename),
    onSuccess: (res) => {
      setErrorMsg(null);
      setStatusMsg(`Restored database from ${res.restored}`);
      void queryClient.invalidateQueries();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const clearMutation = useMutation({
    mutationFn: deleteAllData,
    onSuccess: () => {
      setConfirmClear(false);
      setClearConfirmText("");
      localStorage.removeItem(HOUSEHOLD_STORAGE_KEY);
      setStatusMsg("All household data deleted.");
      void queryClient.invalidateQueries();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  return {
    confirmClear,
    setConfirmClear,
    clearConfirmText,
    setClearConfirmText,
    backupsQuery,
    backupMutation,
    restoreMutation,
    clearMutation,
  };
}

export default function ReportsPage() {
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const healthQuery = useQuery({ queryKey: ["health"], queryFn: fetchHealth });
  const isDemo = healthQuery.data?.mode === "demo";

  const files = useReportFileHandlers(setStatusMsg, setErrorMsg);
  const ops = useBackupAndClearMutations(isDemo, setStatusMsg, setErrorMsg);

  return (
    <section className="max-w-[780px] space-y-6">
      <header className="space-y-1">
        <h1>Reports &amp; Data</h1>
        <p className="text-text-2">
          Export PDF/CSV reports, back up or restore your local SQLite database, or clear data.
        </p>
      </header>

      {isDemo && (
        <div
          role="status"
          className="rounded-lg border border-amber-400 bg-amber-50 p-4 text-sm text-amber-900"
        >
          Demo mode uses temporary storage. Local SQLite backups and restores are disabled.
        </div>
      )}
      {statusMsg && (
        <p role="status" className="rounded border border-border bg-surface p-3 text-sm">
          {statusMsg}
        </p>
      )}
      {errorMsg && (
        <p
          role="alert"
          className="rounded border border-danger bg-danger-tint p-3 text-sm text-danger"
        >
          {errorMsg}
        </p>
      )}

      <ExportReportsCard
        onReportDownload={(fmt) => void files.handleReportDownload(fmt)}
        onJsonExport={() => void files.handleJsonExport()}
      />
      <ImportBundleCard
        dryRunPreview={files.dryRunPreview}
        onFileSelected={(f) => void files.handleFileSelected(f)}
        onConfirmImport={() => void files.handleConfirmImport()}
        onCancelImport={files.clearPendingImport}
      />
      {!isDemo && (
        <BackupsCard
          backups={ops.backupsQuery.data ?? []}
          isCreating={ops.backupMutation.isPending}
          onCreateBackup={() => ops.backupMutation.mutate()}
          onRestoreBackup={(name) => ops.restoreMutation.mutate(name)}
        />
      )}
      <ClearDataCard
        confirmClear={ops.confirmClear}
        clearConfirmText={ops.clearConfirmText}
        isClearing={ops.clearMutation.isPending}
        onStartConfirm={() => ops.setConfirmClear(true)}
        onCancelConfirm={() => {
          ops.setConfirmClear(false);
          ops.setClearConfirmText("");
        }}
        onChangeConfirmText={ops.setClearConfirmText}
        onConfirmClear={() => ops.clearMutation.mutate()}
      />
    </section>
  );
}
