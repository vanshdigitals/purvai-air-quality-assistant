import { ChevronDown } from "lucide-react";

import type { AirQualityResponse } from "../../lib/api";

const POLLUTANT_LABELS: Record<string, string> = {
  pm25: "PM2.5",
  pm10: "PM10",
  no2: "NO₂",
  o3: "O₃",
  co: "CO",
  so2: "SO₂",
};

export function TodayPollutantDetails({ air }: { air: AirQualityResponse }) {
  return (
    <details className="purvai-card p-5">
      <summary className="flex min-h-[44px] cursor-pointer list-none items-center justify-between font-heading text-base font-medium text-text">
        <span>Pollutant breakdown</span>
        <ChevronDown size={18} aria-hidden />
      </summary>
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {Object.entries(air.pollutants).map(([key, reading]) => {
          const isDominant = key === air.dominant_pollutant;
          return (
            <div
              key={key}
              className="flex items-center justify-between rounded-[6px] border border-border bg-subtle px-4 py-3"
            >
              <div>
                <div className="flex items-center gap-2 font-heading text-sm font-medium">
                  <span>{POLLUTANT_LABELS[key] ?? key.toUpperCase()}</span>
                  {isDominant && (
                    <span className="rounded-full border border-border bg-surface px-2 py-0.5 text-xs text-text-2">
                      Dominant
                    </span>
                  )}
                </div>
                <div className="tabular-data text-xs text-text-2">
                  {reading.value} {reading.unit}
                </div>
              </div>
              <div className="tabular-data text-right">
                <div className="text-xs text-muted">Sub-index</div>
                <div className="text-base font-semibold">{reading.sub_index}</div>
              </div>
            </div>
          );
        })}
      </div>
    </details>
  );
}
