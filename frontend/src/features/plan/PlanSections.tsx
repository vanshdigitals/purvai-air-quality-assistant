import { ChevronDown, RefreshCw, ShieldCheck } from "lucide-react";
import type { KeyboardEvent, RefObject } from "react";

import { AqiCategoryChip } from "../../components/AqiCategoryChip";
import type { PlanPeriod } from "../../lib/api";

export type PlanDay = "today" | "tomorrow";

const PERIOD_TITLES: Record<string, string> = {
  morning: "Morning",
  afternoon: "Afternoon",
  evening: "Evening",
  night: "Night",
};

function resolveNextDayIndex(key: string, currentIndex: number): number | null {
  if (key === "Home") return 0;
  if (key === "End") return 1;
  if (key === "ArrowRight" || key === "ArrowLeft") return currentIndex === 0 ? 1 : 0;
  return null;
}

export function PlanDayToggle({
  day,
  dayRefs,
  isPending,
  onSelectDay,
  onRebuild,
}: {
  day: PlanDay;
  dayRefs: RefObject<Array<HTMLButtonElement | null>>;
  isPending: boolean;
  onSelectDay: (next: PlanDay) => void;
  onRebuild: () => void;
}) {
  const handleDayKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const nextIndex = resolveNextDayIndex(event.key, index);
    if (nextIndex === null) return;
    event.preventDefault();
    onSelectDay(nextIndex === 0 ? "today" : "tomorrow");
    dayRefs.current[nextIndex]?.focus();
  };

  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div
        role="radiogroup"
        aria-label="Plan day"
        className="inline-flex gap-1 rounded-[10px] border border-border bg-subtle p-1"
      >
        {(["today", "tomorrow"] as const).map((option, idx) => {
          const selected = day === option;
          return (
            <button
              key={option}
              ref={(el) => {
                dayRefs.current[idx] = el;
              }}
              type="button"
              role="radio"
              aria-checked={selected}
              tabIndex={selected ? 0 : -1}
              onClick={() => onSelectDay(option)}
              onKeyDown={(e) => handleDayKeyDown(e, idx)}
              className="purvai-segment"
            >
              {option === "today" ? "Today" : "Tomorrow"}
            </button>
          );
        })}
      </div>

      <button
        type="button"
        disabled={isPending}
        onClick={onRebuild}
        className="purvai-btn purvai-btn-tertiary"
      >
        <RefreshCw size={18} aria-hidden />
        <span>Rebuild</span>
      </button>
    </div>
  );
}

function PastPeriodCard({ period, title }: { period: PlanPeriod; title: string }) {
  return (
    <details className="purvai-card border-border bg-subtle p-5 text-text-2">
      <summary className="flex min-h-[44px] cursor-pointer list-none items-center justify-between">
        <div>
          <span className="font-heading text-base font-medium text-text-2">{title}</span>{" "}
          <span className="tabular-data text-xs text-muted">
            {period.start}–{period.end}
          </span>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted">
          <span>Earlier today</span>
          <ChevronDown size={16} aria-hidden />
        </div>
      </summary>
      <p className="mt-3 text-xs text-muted">
        Peak AQI in this window was <span className="tabular-data">{period.aqi}</span>.
      </p>
    </details>
  );
}

export function PlanPeriodCard({ period }: { period: PlanPeriod }) {
  const title = PERIOD_TITLES[period.period] ?? period.period;
  if (period.past) {
    return <PastPeriodCard period={period} title={title} />;
  }

  return (
    <section aria-label={`${title} plan`} className="purvai-card space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">{title}</h2>
          <p className="tabular-data text-xs text-muted">
            {period.start}–{period.end} IST · Peak AQI {period.aqi}
          </p>
        </div>
        <AqiCategoryChip category={period.level} />
      </div>

      <ul className="space-y-2.5">
        {period.items.map((item) => (
          <li
            key={item.action_id}
            className="flex items-start justify-between gap-3 rounded-[6px] border border-border bg-subtle px-3 py-2.5 text-sm"
          >
            <span className="flex items-start gap-2">
              <ShieldCheck size={16} className="mt-0.5 shrink-0 text-accent" aria-hidden />
              <span>
                <span className="block font-medium text-text">{item.text}</span>
                {item.why && <span className="mt-0.5 block text-xs text-text-2">{item.why}</span>}
              </span>
            </span>
            <span className="shrink-0 rounded-full border border-border bg-surface px-2 py-0.5 text-xs text-text-2">
              {item.tag === "ai_wording" ? "AI wording" : "Rule"}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
