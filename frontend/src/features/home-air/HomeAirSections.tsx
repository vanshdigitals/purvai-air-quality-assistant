import { AlertTriangle, CheckCircle2, Wind } from "lucide-react";
import type { FormEvent, RefObject } from "react";

import type { HomeAirCalcResponse, HomeAirTipsResponse } from "../../lib/api";
import { formatIstTimeWithZone } from "../../lib/datetime";

export interface FieldErrors {
  length_m?: string;
  width_m?: string;
  height_m?: string;
  cadr_m3h?: string;
}

function NumericUnitField({
  id,
  label,
  unit,
  step,
  value,
  error,
  errorId,
  helpId,
  padClass,
  onChange,
}: {
  id: string;
  label: string;
  unit: string;
  step: string;
  value: string;
  error?: string;
  errorId: string;
  helpId?: string;
  padClass: string;
  onChange: (val: string) => void;
}) {
  const describedBy = [error ? errorId : null, helpId ?? null].filter(Boolean).join(" ");
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          type="number"
          step={step}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          aria-invalid={Boolean(error)}
          aria-describedby={describedBy || undefined}
          className={`purvai-input tabular-data ${padClass} ${error ? "purvai-input-error" : ""}`}
        />
        <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-xs text-muted">
          {unit}
        </span>
      </div>
      {error && (
        <p id={errorId} className="mt-1 text-xs text-danger">
          {error}
        </p>
      )}
    </div>
  );
}

interface HomeAirFormProps {
  lengthStr: string;
  widthStr: string;
  heightStr: string;
  cadrStr: string;
  errors: FieldErrors;
  errorSummaryRef: RefObject<HTMLDivElement | null>;
  isPending: boolean;
  onLengthChange: (val: string) => void;
  onWidthChange: (val: string) => void;
  onHeightChange: (val: string) => void;
  onCadrChange: (val: string) => void;
  onSubmit: (event: FormEvent) => void;
}

function FormErrorSummary({
  errors,
  summaryRef,
}: {
  errors: FieldErrors;
  summaryRef: RefObject<HTMLDivElement | null>;
}) {
  const errorList = Object.entries(errors).filter(
    (entry): entry is [string, string] => typeof entry[1] === "string"
  );
  if (errorList.length === 0) return null;
  return (
    <div
      ref={summaryRef}
      tabIndex={-1}
      role="alert"
      className="rounded-[6px] border border-danger bg-danger-tint p-3 text-sm text-danger"
    >
      <p className="font-medium">Please fix the following inputs:</p>
      <ul className="mt-1 list-disc pl-5">
        {errorList.map(([field, msg]) => (
          <li key={field}>{msg}</li>
        ))}
      </ul>
    </div>
  );
}

export function HomeAirForm({
  lengthStr,
  widthStr,
  heightStr,
  cadrStr,
  errors,
  errorSummaryRef,
  isPending,
  onLengthChange,
  onWidthChange,
  onHeightChange,
  onCadrChange,
  onSubmit,
}: HomeAirFormProps) {
  return (
    <form onSubmit={onSubmit} noValidate className="purvai-card space-y-5 p-6 lg:col-span-6">
      <h2 className="text-xl font-semibold">Room &amp; purifier calculator</h2>
      <FormErrorSummary errors={errors} summaryRef={errorSummaryRef} />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <NumericUnitField
          id="room-length"
          label="Length"
          unit="m"
          step="0.1"
          value={lengthStr}
          error={errors.length_m}
          errorId="err-length"
          padClass="pr-9"
          onChange={onLengthChange}
        />
        <NumericUnitField
          id="room-width"
          label="Width"
          unit="m"
          step="0.1"
          value={widthStr}
          error={errors.width_m}
          errorId="err-width"
          padClass="pr-9"
          onChange={onWidthChange}
        />
        <NumericUnitField
          id="room-height"
          label="Height"
          unit="m"
          step="0.1"
          value={heightStr}
          error={errors.height_m}
          errorId="err-height"
          padClass="pr-9"
          onChange={onHeightChange}
        />
      </div>

      <div>
        <NumericUnitField
          id="purifier-cadr"
          label="Purifier CADR"
          unit="m³/h"
          step="1"
          value={cadrStr}
          error={errors.cadr_m3h}
          errorId="err-cadr"
          helpId="cadr-help"
          padClass="pr-14"
          onChange={onCadrChange}
        />
        <p id="cadr-help" className="mt-1 text-xs text-muted">
          Find CADR on the box or spec sheet.
        </p>
      </div>

      <button type="submit" disabled={isPending} className="purvai-btn purvai-btn-primary">
        Calculate ACH
      </button>
    </form>
  );
}

function AchResultCard({ calc }: { calc: HomeAirCalcResponse }) {
  return (
    <section aria-live="polite" className="purvai-card space-y-4 p-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <div className="text-xs font-medium uppercase tracking-wide text-muted">
            Air changes per hour
          </div>
          <div className="aqi-hero-number text-text">{calc.ach.toFixed(1)}</div>
          <div className="text-sm text-text-2">
            ACH · Room volume{" "}
            <span className="tabular-data font-medium text-text">
              {calc.volume_m3.toFixed(1)} m³
            </span>
          </div>
        </div>

        <span
          className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-medium ${
            calc.meets_target ? "bg-success-tint text-success" : "bg-warning-tint text-warning"
          }`}
        >
          {calc.meets_target ? (
            <>
              <CheckCircle2 size={16} aria-hidden />
              <span>Meets target</span>
            </>
          ) : (
            <>
              <AlertTriangle size={16} aria-hidden />
              <span>Below target</span>
            </>
          )}
        </span>
      </div>

      <p className="text-sm text-text-2">
        Target: 5 air changes per hour in smog season (Purvai design target). Required CADR for this
        room:{" "}
        <span className="tabular-data font-medium text-text">{calc.cadr_needed_m3h} m³/h</span>.
      </p>
    </section>
  );
}

export function HomeAirResults({
  calcResult,
  tips,
}: {
  calcResult: HomeAirCalcResponse | undefined;
  tips: HomeAirTipsResponse | undefined;
}) {
  return (
    <div className="space-y-4 lg:col-span-6">
      {calcResult && <AchResultCard calc={calcResult} />}

      {tips?.ventilation_hour && (
        <section className="purvai-card flex items-center justify-between gap-3 p-5">
          <div className="flex items-center gap-3">
            <Wind size={20} className="shrink-0 text-accent" aria-hidden />
            <div>
              <div className="text-sm font-medium text-text">
                Cleanest daytime ventilation window:{" "}
                <span className="tabular-data">{formatIstTimeWithZone(tips.ventilation_hour)}</span>
              </div>
              <div className="text-xs text-muted">Based on 12-hour forecast</div>
            </div>
          </div>
          <span className="rounded-full border border-border bg-subtle px-2.5 py-0.5 text-xs font-medium text-text-2">
            Modelled
          </span>
        </section>
      )}

      {tips && (
        <section aria-labelledby="home-tips-heading" className="purvai-card space-y-3 p-6">
          <h2 id="home-tips-heading" className="text-xl font-semibold">
            Indoor tips
          </h2>
          <ul className="space-y-2.5 text-sm">
            {tips.tips.map((tip) => (
              <li
                key={tip.tip_id}
                className="flex items-start justify-between gap-3 rounded-[6px] border border-border bg-subtle px-3.5 py-2.5 text-text"
              >
                <span>{tip.text}</span>
                <span className="shrink-0 rounded-full border border-border bg-surface px-2 py-0.5 text-xs text-text-2">
                  {tip.tag === "ai_wording" ? "AI wording" : "Rule"}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
