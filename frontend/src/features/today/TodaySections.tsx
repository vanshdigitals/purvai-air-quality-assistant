import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Info,
  RefreshCw,
  ShieldCheck,
  WifiOff,
} from "lucide-react";
import type { RefObject } from "react";
import { Link } from "react-router";

import { AqiCategoryChip, CATEGORY_LABELS } from "../../components/AqiCategoryChip";
import type { AirQualityResponse, GrapInfo, VerdictAction } from "../../lib/api";
import { formatHoursOld } from "../../lib/datetime";

export function TodayLoadingView() {
  return (
    <div aria-busy="true" aria-label="Loading air quality overview" className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1>Today</h1>
      </div>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="purvai-card h-[240px] animate-pulse bg-subtle p-6 lg:col-span-7" />
        <div className="purvai-card h-[240px] animate-pulse bg-subtle p-6 lg:col-span-5" />
      </div>
    </div>
  );
}

export function TodayErrorView({
  message,
  isOnline,
  isFetching,
  onRetry,
}: {
  message: string;
  isOnline: boolean;
  isFetching: boolean;
  onRetry: () => void;
}) {
  return (
    <div className="space-y-6">
      <h1>Today</h1>
      <div
        role="alert"
        className="purvai-card max-w-[720px] space-y-4 border-danger bg-danger-tint p-6 text-danger"
      >
        <div className="flex items-start gap-2">
          <AlertCircle size={18} className="mt-0.5 shrink-0" aria-hidden />
          <p className="text-sm">{message}</p>
        </div>
        <button
          type="button"
          disabled={!isOnline || isFetching}
          onClick={onRetry}
          className="purvai-btn purvai-btn-primary"
        >
          <RefreshCw size={18} aria-hidden />
          <span>Retry</span>
        </button>
      </div>
    </div>
  );
}

export function TodayStatusBanners({
  offlineWithCache,
  stale,
  ageMinutes,
  servedFromCache,
  observedIst,
}: {
  offlineWithCache: boolean;
  stale: boolean;
  ageMinutes: number;
  servedFromCache: boolean;
  observedIst: string;
}) {
  return (
    <>
      {offlineWithCache && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-[6px] border border-warning bg-warning-tint px-4 py-3 text-sm text-warning"
        >
          <WifiOff size={18} className="shrink-0" aria-hidden />
          <span>Offline, showing data from {observedIst}</span>
        </div>
      )}
      {stale && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-[6px] border border-warning bg-warning-tint px-4 py-3 text-sm text-warning"
        >
          <AlertTriangle size={18} className="shrink-0" aria-hidden />
          <span>Data is {formatHoursOld(ageMinutes)} old. Showing the last reading.</span>
        </div>
      )}
      {servedFromCache && (
        <p className="text-sm text-text-2">Showing saved data from {observedIst}</p>
      )}
    </>
  );
}

function AqiHeroCard({
  air,
  sourceLine,
  showIndicativeNote,
  onToggleIndicative,
}: {
  air: AirQualityResponse;
  sourceLine: string;
  showIndicativeNote: boolean;
  onToggleIndicative: () => void;
}) {
  const aqiDisplay = air.aqi_is_floor ? `${air.aqi}+` : String(air.aqi);
  const categoryWord = CATEGORY_LABELS[air.category];
  const aqiAriaLabel = `${air.aqi}, ${categoryWord}, CPCB scale, ${air.source_label}`;

  return (
    <section
      aria-label={aqiAriaLabel}
      className="purvai-card flex flex-col justify-between space-y-4 p-6 lg:col-span-5"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="aqi-hero-number text-text">{aqiDisplay}</div>
          <div className="mt-1 text-sm font-medium text-text-2">CPCB AQI</div>
        </div>
        <AqiCategoryChip category={air.category} showBar />
      </div>

      <div className="space-y-2 border-t border-border pt-4 text-sm text-text-2">
        <p>{sourceLine}</p>
        {air.indicative && (
          <div>
            <button
              type="button"
              aria-expanded={showIndicativeNote}
              onClick={onToggleIndicative}
              className="inline-flex min-h-[44px] items-center gap-1.5 text-xs font-medium text-text-2 underline underline-offset-4"
            >
              <Info size={14} aria-hidden />
              <span>Indicative</span>
            </button>
            {showIndicativeNote && (
              <p className="mt-1 rounded-[6px] bg-subtle p-2.5 text-xs text-text-2">
                Official CPCB NAQI uses 24-hour and 8-hour averages; real-time station and modelled
                readings cover shorter windows, so values are labelled indicative.
              </p>
            )}
          </div>
        )}
      </div>
    </section>
  );
}

export function TodayVerdictAndHero({
  air,
  sensitiveNote,
  sourceLine,
  showIndicativeNote,
  onToggleIndicative,
  onOpenMeaningSheet,
  meaningBtnRef,
}: {
  air: AirQualityResponse;
  sensitiveNote: string | null;
  sourceLine: string;
  showIndicativeNote: boolean;
  onToggleIndicative: () => void;
  onOpenMeaningSheet: () => void;
  meaningBtnRef: RefObject<HTMLButtonElement | null>;
}) {
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      <section
        aria-live="polite"
        aria-labelledby="verdict-headline"
        className="purvai-verdict-hero flex flex-col justify-between space-y-5 p-6 lg:col-span-7"
      >
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-medium uppercase tracking-wide text-muted">
              Right now · Your household
            </span>
            <span className="rounded-full border border-border bg-surface px-2.5 py-0.5 text-xs font-medium text-text-2">
              Rule
            </span>
          </div>
          <h2 id="verdict-headline">{air.verdict.headline}</h2>
          {sensitiveNote && <p className="text-sm text-text-2">{sensitiveNote}</p>}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Link to="/plan" className="purvai-btn purvai-btn-primary">
            <span>Plan my day</span>
            <ArrowRight size={18} aria-hidden />
          </Link>
          <Link to="/ask" className="purvai-btn purvai-btn-tertiary">
            Ask about today
          </Link>
          <button
            ref={meaningBtnRef}
            type="button"
            onClick={onOpenMeaningSheet}
            className="purvai-btn purvai-btn-ghost"
          >
            What does this mean?
          </button>
        </div>
      </section>

      <AqiHeroCard
        air={air}
        sourceLine={sourceLine}
        showIndicativeNote={showIndicativeNote}
        onToggleIndicative={onToggleIndicative}
      />
    </div>
  );
}

export function TodayGrapBanner({ grap }: { grap: GrapInfo }) {
  return (
    <aside
      aria-label="GRAP status"
      className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-border bg-info-tint px-4 py-3 text-sm text-info"
    >
      <div className="flex items-center gap-2.5">
        <Info size={18} className="shrink-0" aria-hidden />
        <span>
          GRAP Stage {grap.stage} is in force for Delhi NCR. (Order date:{" "}
          <span className="tabular-data">{grap.order_date}</span>)
        </span>
      </div>
      <a
        href={grap.source_url}
        target="_blank"
        rel="noreferrer"
        className="inline-flex min-h-[44px] items-center font-medium underline underline-offset-4"
      >
        CAQM notice
      </a>
    </aside>
  );
}

export function TodayActionsGrid({ actions }: { actions: VerdictAction[] }) {
  return (
    <section aria-labelledby="actions-heading" className="space-y-3">
      <h2 id="actions-heading" className="text-xl font-semibold">
        What to do right now
      </h2>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {actions.map((action) => (
          <div
            key={action.action_id}
            className="purvai-card flex flex-col justify-between gap-3 p-5"
          >
            <div className="flex items-start gap-2.5">
              <ShieldCheck size={18} className="mt-0.5 shrink-0 text-accent" aria-hidden />
              <p className="text-sm font-medium text-text">{action.text}</p>
            </div>
            <div>
              <span className="rounded-full border border-border bg-subtle px-2.5 py-0.5 text-xs font-medium text-text-2">
                Rule
              </span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
