import { useMutation, useQuery } from "@tanstack/react-query";
import { AlertCircle, Info } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";

import { ApiError, buildPlan, fetchHousehold, type DailyPlanResponse } from "../../lib/api";
import { formatIstTimeWithZone } from "../../lib/datetime";
import { PlanDayToggle, PlanPeriodCard, type PlanDay } from "./PlanSections";

function PlanDetailsBody({ plan }: { plan: DailyPlanResponse }) {
  return (
    <>
      {plan.generated_by === "template" && plan.note && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-[6px] border border-border bg-info-tint px-4 py-3 text-sm text-info"
        >
          <Info size={18} className="shrink-0" aria-hidden />
          <span>{plan.note}</span>
        </div>
      )}

      {plan.summary && (
        <section className="purvai-card flex flex-wrap items-center justify-between gap-3 p-5">
          <p className="text-sm text-text">{plan.summary}</p>
          <span className="rounded-full border border-border bg-surface px-2.5 py-0.5 text-xs text-text-2">
            AI wording
          </span>
        </section>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {plan.periods.map((period) => (
          <PlanPeriodCard key={period.period} period={period} />
        ))}
      </div>

      <p className="text-xs text-muted">
        Built {formatIstTimeWithZone(plan.generated_at)} from CPCB and CAMS data
      </p>
    </>
  );
}

export default function PlanPage() {
  const [day, setDay] = useState<PlanDay>("today");
  const dayRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const householdQuery = useQuery({
    queryKey: ["household"],
    queryFn: fetchHousehold,
    retry: false,
  });

  const planMutation = useMutation({
    mutationFn: ({ targetDay, force }: { targetDay: PlanDay; force: boolean }) =>
      buildPlan(targetDay, force),
  });

  useEffect(() => {
    if (householdQuery.data) {
      planMutation.mutate({ targetDay: day, force: false });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [day, householdQuery.data?.id]);

  const plan = planMutation.data;
  const errorMessage =
    planMutation.error instanceof ApiError
      ? planMutation.error.message
      : "Could not build protection plan.";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <h1>Daily Protection Plan</h1>
          <p className="text-text-2">
            Four time windows tailored from forecast and station air readings.
          </p>
        </div>

        <Link to="/today" className="purvai-btn purvai-btn-ghost">
          Back to Today
        </Link>
      </div>

      <PlanDayToggle
        day={day}
        dayRefs={dayRefs}
        isPending={planMutation.isPending}
        onSelectDay={setDay}
        onRebuild={() => planMutation.mutate({ targetDay: day, force: true })}
      />

      {day === "tomorrow" && (
        <p className="text-sm text-text-2">
          <span className="rounded-full border border-border bg-subtle px-2.5 py-0.5 text-xs font-medium text-text-2">
            Modelled
          </span>{" "}
          Tomorrow&apos;s plan uses Open-Meteo CAMS hourly forecast data.
        </p>
      )}

      {planMutation.isPending && !plan && (
        <div aria-busy="true" className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {[0, 1, 2, 3].map((slot) => (
            <div key={slot} className="purvai-card h-[160px] animate-pulse bg-subtle p-5" />
          ))}
        </div>
      )}

      {planMutation.isError && (
        <div
          role="alert"
          className="purvai-card flex items-start gap-2 border-danger bg-danger-tint p-5 text-sm text-danger"
        >
          <AlertCircle size={18} className="mt-0.5 shrink-0" aria-hidden />
          <span>{errorMessage}</span>
        </div>
      )}

      {plan && <PlanDetailsBody plan={plan} />}
    </div>
  );
}
