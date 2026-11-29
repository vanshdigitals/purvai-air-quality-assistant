import { ApiError, apiFetch, apiJson, getOrCreateDemoHouseholdId } from "./apiClient";
import type {
  ActivityCreateInput,
  ActivityItem,
  BackupItem,
  ImpactSummary,
  ImportApplyResponse,
  ImportDryRunResponse,
} from "./apiTypes";

export function fetchActivities(days = 7): Promise<ActivityItem[]> {
  return apiFetch<ActivityItem[]>(`/activities?days=${days}`);
}

export function postActivity(payload: ActivityCreateInput): Promise<ActivityItem> {
  return apiJson<ActivityItem>("/activities", "POST", payload);
}

export function deleteActivity(id: number): Promise<void> {
  return apiFetch<unknown>(`/activities/${id}`, {
    method: "DELETE",
  }).then(() => undefined);
}

export function fetchImpactSummary(days = 7): Promise<ImpactSummary> {
  return apiFetch<ImpactSummary>(`/impact/summary?days=${days}`);
}

export async function downloadReport(format: "pdf" | "csv", days = 7): Promise<Blob> {
  const headers = new Headers();
  headers.set("X-Purvai-Household", getOrCreateDemoHouseholdId());
  const response = await fetch(`/api/v1/reports/${format}?days=${days}`, {
    method: "POST",
    headers,
  });
  if (!response.ok) {
    throw new ApiError(
      `Failed to generate ${format.toUpperCase()} report`,
      "REPORT_ERROR",
      response.status
    );
  }
  return response.blob();
}

export function exportData(): Promise<unknown> {
  return apiFetch<unknown>("/data/export");
}

export function importData(payload: unknown, dryRun: true): Promise<ImportDryRunResponse>;
export function importData(payload: unknown, dryRun: false): Promise<ImportApplyResponse>;
export function importData(
  payload: unknown,
  dryRun: boolean
): Promise<ImportDryRunResponse | ImportApplyResponse> {
  return apiJson<ImportDryRunResponse | ImportApplyResponse>(
    `/data/import?dry_run=${dryRun ? "true" : "false"}`,
    "POST",
    payload
  );
}

export function createBackup(): Promise<BackupItem> {
  return apiFetch<BackupItem>("/db/backup", { method: "POST" });
}

export function fetchBackups(): Promise<BackupItem[]> {
  return apiFetch<BackupItem[]>("/db/backups");
}

export function restoreBackup(filename: string): Promise<{ restored: string; status: string }> {
  return apiJson<{ restored: string; status: string }>("/db/restore", "POST", { filename });
}

export function deleteAllData(): Promise<{ deleted: boolean }> {
  return apiJson<{ deleted: boolean }>("/data", "DELETE", { confirm: "DELETE" });
}
