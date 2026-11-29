import { useQuery } from "@tanstack/react-query";
import { lazy, Suspense, useEffect, useRef, useState } from "react";

import {
  ApiError,
  fetchAir,
  fetchAirForecast,
  fetchHousehold,
  type AirQualityResponse,
  type MemberInput,
} from "../../lib/api";
import { formatIstTimeWithZone } from "../../lib/datetime";
import { TodayPollutantDetails } from "./TodayPollutants";
import {
  TodayActionsGrid,
  TodayErrorView,
  TodayGrapBanner,
  TodayLoadingView,
  TodayStatusBanners,
  TodayVerdictAndHero,
} from "./TodaySections";
import { WhatDoesThisMeanSheet } from "./WhatDoesThisMeanSheet";

const ForecastSection = lazy(() => import("./ForecastSection"));

const FORECAST_HOURS = 12;
const REFRESH_MS = 30 * 60 * 1000;

function sensitiveReasonText(members: MemberInput[]): string | null {
  const parts: string[] = [];
  if (members.some((m) => m.kind === "child_u12" && m.count > 0)) parts.push("a child");
  if (members.some((m) => m.kind === "adult_65p" && m.count > 0)) parts.push("an older adult");
  if (members.some((m) => m.kind === "heart_lung" && m.count > 0)) {
    parts.push("someone with heart or lung sensitivity");
  }
  if (parts.length === 0) return null;
  if (parts.length === 1) return `Your household includes ${parts[0]}, so stricter rules apply.`;
  const joined =
    parts.length === 2
      ? `${parts[0]} and ${parts[1]}`
      : `${parts.slice(0, -1).join(", ")}, and ${parts[parts.length - 1]}`;
  return `Your household includes ${joined}, so stricter rules apply.`;
}

function useOnlineStatus(): boolean {
  const [isOnline, setIsOnline] = useState(() =>
    typeof navigator !== "undefined" ? navigator.onLine : true
  );
  useEffect(() => {
    const goOnline = () => setIsOnline(true);
    const goOffline = () => setIsOnline(false);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, []);
  return isOnline;
}

function formatSourceLine(air: AirQualityResponse, observedIst: string): string {
  if (air.source.provider === "CPCB" && air.source.station) {
    return `${air.source_label} · CPCB station · ${air.source.station} · ${air.source.distance_km} km · ${observedIst}`;
  }
  return `${air.source_label} · ${air.source.provider} · ${observedIst}`;
}

function extractErrorMessage(err: unknown): string {
  if (err instanceof ApiError || err instanceof Error) return err.message;
  return "Unable to load air quality right now.";
}

function useTodayQueries() {
  const householdQuery = useQuery({
    queryKey: ["household"],
    queryFn: fetchHousehold,
    retry: false,
  });
  const loc = householdQuery.data?.location;
  const lat = loc?.lat ?? 0;
  const lon = loc?.lon ?? 0;
  const enabled = Boolean(loc);

  const airQuery = useQuery({
    queryKey: ["air", loc?.lat, loc?.lon],
    queryFn: () => fetchAir(lat, lon),
    enabled,
    refetchInterval: REFRESH_MS,
  });

  const forecastQuery = useQuery({
    queryKey: ["air", "forecast", loc?.lat, loc?.lon],
    queryFn: () => fetchAirForecast(lat, lon, FORECAST_HOURS),
    enabled,
    refetchInterval: REFRESH_MS,
  });

  return { householdQuery, airQuery, forecastQuery, hasLocation: enabled };
}

function TodayLoadedContent({
  air,
  locationLabel,
  members,
  forecast,
  offlineWithCache,
}: {
  air: AirQualityResponse;
  locationLabel: string;
  members: MemberInput[];
  forecast: Awaited<ReturnType<typeof fetchAirForecast>> | undefined;
  offlineWithCache: boolean;
}) {
  const [sheetOpen, setSheetOpen] = useState(false);
  const [showIndicativeNote, setShowIndicativeNote] = useState(false);
  const meaningBtnRef = useRef<HTMLButtonElement>(null);
  const observedIst = formatIstTimeWithZone(air.observed_at);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h1>Today</h1>
        <p className="text-sm text-text-2">{locationLabel}</p>
      </div>
      <TodayStatusBanners
        offlineWithCache={offlineWithCache}
        stale={air.stale}
        ageMinutes={air.age_minutes}
        servedFromCache={air.served_from_cache}
        observedIst={observedIst}
      />
      <TodayVerdictAndHero
        air={air}
        sensitiveNote={sensitiveReasonText(members)}
        sourceLine={formatSourceLine(air, observedIst)}
        showIndicativeNote={showIndicativeNote}
        onToggleIndicative={() => setShowIndicativeNote((prev) => !prev)}
        onOpenMeaningSheet={() => setSheetOpen(true)}
        meaningBtnRef={meaningBtnRef}
      />
      {air.grap && <TodayGrapBanner grap={air.grap} />}
      <TodayActionsGrid actions={air.verdict.actions} />
      {forecast && (
        <Suspense
          fallback={
            <div className="purvai-card h-[340px] animate-pulse bg-subtle p-6" aria-busy="true" />
          }
        >
          <ForecastSection forecast={forecast} />
        </Suspense>
      )}
      <TodayPollutantDetails air={air} />
      <WhatDoesThisMeanSheet
        open={sheetOpen}
        currentCategory={air.category}
        onClose={() => setSheetOpen(false)}
        returnFocusRef={meaningBtnRef}
      />
    </div>
  );
}

export default function TodayPage() {
  const isOnline = useOnlineStatus();
  const { householdQuery, airQuery, forecastQuery, hasLocation } = useTodayQueries();

  if (householdQuery.isLoading || (hasLocation && airQuery.isLoading && !airQuery.data)) {
    return <TodayLoadingView />;
  }
  const air = airQuery.data;
  if (!air && airQuery.isError) {
    return (
      <TodayErrorView
        message={extractErrorMessage(airQuery.error)}
        isOnline={isOnline}
        isFetching={airQuery.isFetching}
        onRetry={() => void airQuery.refetch()}
      />
    );
  }
  if (!air || !householdQuery.data) return null;

  return (
    <TodayLoadedContent
      air={air}
      locationLabel={householdQuery.data.location.label}
      members={householdQuery.data.members}
      forecast={forecastQuery.data}
      offlineWithCache={!isOnline || airQuery.isError}
    />
  );
}
