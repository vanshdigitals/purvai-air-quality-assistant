import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { ActivityItem, ImpactSummary } from "../../lib/api";

export const TRAVEL_MODES = [
  { value: "metro", label: "Metro" },
  { value: "bus_diesel", label: "Bus (Diesel)" },
  { value: "bus_cng", label: "Bus (CNG)" },
  { value: "cycle", label: "Cycle" },
  { value: "walk", label: "Walk" },
  { value: "auto_cng", label: "Auto (CNG)" },
  { value: "scooter", label: "Scooter" },
  { value: "car_petrol", label: "Car (Petrol)" },
];

export function ImpactSummaryCards({ summary }: { summary: ImpactSummary | undefined }) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
      <div className="rounded-lg border border-border bg-surface p-4">
        <div className="text-sm text-text-2">Trips (7 days)</div>
        <div className="mt-1 text-2xl font-semibold">{summary ? summary.trips : "—"}</div>
      </div>
      <div className="rounded-lg border border-border bg-surface p-4">
        <div className="flex items-center justify-between text-sm text-text-2">
          <span>CO₂ avoided</span>
          <span className="rounded-full border border-border bg-subtle px-2 py-0.5 text-xs">
            Estimated
          </span>
        </div>
        <div className="mt-1 text-2xl font-semibold">
          {summary ? `${summary.co2_saved_kg.toFixed(2)} kg` : "—"}
        </div>
      </div>
      <div className="rounded-lg border border-border bg-surface p-4">
        <div className="text-sm text-text-2">Distance shifted</div>
        <div className="mt-1 text-2xl font-semibold">
          {summary ? `${summary.distance_km.toFixed(1)} km` : "—"}
        </div>
      </div>
    </div>
  );
}

function ModeSelectField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (val: string) => void;
}) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span>{label}</span>
      <select
        aria-label={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="rounded border border-border bg-bg px-3 py-2"
      >
        {TRAVEL_MODES.map((m) => (
          <option key={m.value} value={m.value}>
            {m.label}
          </option>
        ))}
      </select>
    </label>
  );
}

export function ImpactLogForm({
  mode,
  replacedMode,
  distanceKm,
  errorMsg,
  isSaving,
  onModeChange,
  onReplacedModeChange,
  onDistanceChange,
  onSubmit,
}: {
  mode: string;
  replacedMode: string;
  distanceKm: string;
  errorMsg: string | null;
  isSaving: boolean;
  onModeChange: (val: string) => void;
  onReplacedModeChange: (val: string) => void;
  onDistanceChange: (val: string) => void;
  onSubmit: () => void;
}) {
  return (
    <form
      className="rounded-lg border border-border bg-surface p-4 space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit();
      }}
    >
      <h2 className="text-base font-semibold">Log a trip</h2>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <ModeSelectField label="Mode taken" value={mode} onChange={onModeChange} />
        <ModeSelectField
          label="Replaced mode"
          value={replacedMode}
          onChange={onReplacedModeChange}
        />
        <label className="flex flex-col gap-1 text-sm">
          <span>Distance (km)</span>
          <input
            aria-label="Distance (km)"
            type="number"
            min="0.1"
            max="500"
            step="0.1"
            value={distanceKm}
            onChange={(e) => onDistanceChange(e.target.value)}
            className="rounded border border-border bg-bg px-3 py-2"
          />
        </label>
      </div>
      {errorMsg && (
        <p role="alert" className="text-sm text-danger">
          {errorMsg}
        </p>
      )}
      <button
        type="submit"
        disabled={isSaving}
        className="rounded px-4 py-2 text-sm font-medium purvai-btn-primary disabled:opacity-50"
      >
        {isSaving ? "Saving..." : "Log trip"}
      </button>
    </form>
  );
}

function ActivityTable({
  activities,
  confirmDeleteId,
  onRequestDelete,
  onCancelDelete,
  onConfirmDelete,
}: {
  activities: ActivityItem[];
  confirmDeleteId: number | null;
  onRequestDelete: (id: number) => void;
  onCancelDelete: () => void;
  onConfirmDelete: (id: number) => void;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-border text-text-2">
            <th className="py-2">Date</th>
            <th className="py-2">Mode</th>
            <th className="py-2">Replaced</th>
            <th className="py-2">Distance</th>
            <th className="py-2">CO₂ avoided</th>
            <th className="py-2">Action</th>
          </tr>
        </thead>
        <tbody>
          {activities.map((act) => (
            <tr key={act.id} className="border-b border-border">
              <td className="py-2">{act.occurred_at.slice(0, 10)}</td>
              <td className="py-2">{act.mode ?? act.kind}</td>
              <td className="py-2">{act.replaced_mode ?? "—"}</td>
              <td className="py-2">{act.distance_km !== null ? `${act.distance_km} km` : "—"}</td>
              <td className="py-2">
                {act.co2_saved_g !== null ? `${Math.round(act.co2_saved_g)} g` : "—"}
              </td>
              <td className="py-2">
                {confirmDeleteId === act.id ? (
                  <span className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => onConfirmDelete(act.id)}
                      className="text-danger underline"
                    >
                      Confirm delete
                    </button>
                    <button
                      type="button"
                      onClick={onCancelDelete}
                      className="text-text-2 underline"
                    >
                      Cancel
                    </button>
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => onRequestDelete(act.id)}
                    className="text-text-2 underline"
                  >
                    Delete
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ImpactActivitySection({
  activities,
  viewMode,
  confirmDeleteId,
  onViewModeChange,
  onRequestDelete,
  onCancelDelete,
  onConfirmDelete,
}: {
  activities: ActivityItem[];
  viewMode: "chart" | "table";
  confirmDeleteId: number | null;
  onViewModeChange: (mode: "chart" | "table") => void;
  onRequestDelete: (id: number) => void;
  onCancelDelete: () => void;
  onConfirmDelete: (id: number) => void;
}) {
  const chartData = activities.map((act) => ({
    label: `${act.mode ?? act.kind} (${act.occurred_at.slice(5, 10)})`,
    co2SavedG: Math.round(act.co2_saved_g ?? 0),
  }));

  return (
    <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-semibold">Recent activity</h2>
        <div className="flex gap-2" role="group" aria-label="View mode">
          <button
            type="button"
            onClick={() => onViewModeChange("chart")}
            aria-pressed={viewMode === "chart"}
            className="rounded border border-border px-3 py-1 text-sm"
          >
            Chart view
          </button>
          <button
            type="button"
            onClick={() => onViewModeChange("table")}
            aria-pressed={viewMode === "table"}
            className="rounded border border-border px-3 py-1 text-sm"
          >
            Table view
          </button>
        </div>
      </div>

      {activities.length === 0 ? (
        <p className="text-sm text-text-2">No trips logged in the last 7 days.</p>
      ) : viewMode === "chart" ? (
        <div className="h-56 w-full" role="img" aria-label="CO2 saved bar chart">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <XAxis dataKey="label" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="co2SavedG" fill="#2e7d32" name="CO₂ avoided (g)" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <ActivityTable
          activities={activities}
          confirmDeleteId={confirmDeleteId}
          onRequestDelete={onRequestDelete}
          onCancelDelete={onCancelDelete}
          onConfirmDelete={onConfirmDelete}
        />
      )}
    </div>
  );
}
