import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import {
  deleteActivity,
  fetchActivities,
  fetchImpactSummary,
  postActivity,
  type ActivityItem,
} from "../../lib/api";
import { ImpactActivitySection, ImpactLogForm, ImpactSummaryCards } from "./ImpactSections";

export default function ImpactPage() {
  const queryClient = useQueryClient();
  const [mode, setMode] = useState("metro");
  const [replacedMode, setReplacedMode] = useState("car_petrol");
  const [distanceKm, setDistanceKm] = useState("10");
  const [viewMode, setViewMode] = useState<"chart" | "table">("chart");
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const summaryQuery = useQuery({
    queryKey: ["impact-summary", 7],
    queryFn: () => fetchImpactSummary(7),
  });
  const activitiesQuery = useQuery({
    queryKey: ["activities", 7],
    queryFn: () => fetchActivities(7),
  });

  const createMutation = useMutation({
    mutationFn: () => {
      const km = Number.parseFloat(distanceKm);
      return postActivity({
        kind: "commute",
        mode,
        replaced_mode: replacedMode,
        distance_km: Number.isFinite(km) ? km : 0,
      });
    },
    onSuccess: () => {
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["activities"] });
      void queryClient.invalidateQueries({ queryKey: ["impact-summary"] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteActivity(id),
    onSuccess: () => {
      setConfirmDeleteId(null);
      void queryClient.invalidateQueries({ queryKey: ["activities"] });
      void queryClient.invalidateQueries({ queryKey: ["impact-summary"] });
    },
  });

  const activities: ActivityItem[] = activitiesQuery.data ?? [];

  return (
    <section className="max-w-[780px] space-y-6">
      <header className="space-y-1">
        <h1>Impact &amp; CO₂ Savings</h1>
        <p className="text-text-2">
          Track commute shifts and estimate lifecycle CO₂e avoided using ITF-2023 India factors.
        </p>
      </header>

      <ImpactSummaryCards summary={summaryQuery.data} />

      <ImpactLogForm
        mode={mode}
        replacedMode={replacedMode}
        distanceKm={distanceKm}
        errorMsg={errorMsg}
        isSaving={createMutation.isPending}
        onModeChange={setMode}
        onReplacedModeChange={setReplacedMode}
        onDistanceChange={setDistanceKm}
        onSubmit={() => createMutation.mutate()}
      />

      <ImpactActivitySection
        activities={activities}
        viewMode={viewMode}
        confirmDeleteId={confirmDeleteId}
        onViewModeChange={setViewMode}
        onRequestDelete={setConfirmDeleteId}
        onCancelDelete={() => setConfirmDeleteId(null)}
        onConfirmDelete={(id) => deleteMutation.mutate(id)}
      />
    </section>
  );
}
