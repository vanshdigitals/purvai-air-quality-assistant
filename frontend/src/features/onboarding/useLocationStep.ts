import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent, type RefObject } from "react";
import { useNavigate, useOutletContext, useSearchParams } from "react-router";

import {
  ApiError,
  fetchHousehold,
  saveHousehold,
  searchLocations,
  type GeocodingResult,
  type LocationPayload,
} from "../../lib/api";
import { getStoredReduceMotion, getStoredTheme } from "../../lib/theme";
import type { OnboardingOutletContext } from "./OnboardingLayout";

function validateManualCoords(
  label: string,
  latStr: string,
  lonStr: string
): { error: string } | { location: LocationPayload } {
  const cleanLabel = label.trim();
  if (!cleanLabel) return { error: "Enter a location label." };
  const lat = Number(latStr);
  const lon = Number(lonStr);
  const validLat = Number.isFinite(lat) && lat >= 6 && lat <= 38;
  const validLon = Number.isFinite(lon) && lon >= 68 && lon <= 98;
  if (!validLat || !validLon) {
    return {
      error: "Purvai currently supports coordinates in India (lat 6 to 38, lon 68 to 98).",
    };
  }
  return {
    location: {
      label: cleanLabel.slice(0, 60),
      lat: Number(lat.toFixed(4)),
      lon: Number(lon.toFixed(4)),
      city: null,
      admin1: null,
      admin2: null,
    },
  };
}

function formatSearchError(err: unknown): string {
  if (err instanceof ApiError && err.code === "RATE_LIMIT_EXCEEDED") return err.message;
  return "Location search is unavailable. Enter coordinates manually below.";
}

function useDebouncedSearchQuery(queryText: string) {
  const [debouncedQuery, setDebouncedQuery] = useState("");
  useEffect(() => {
    const trimmed = queryText.trim();
    if (trimmed.length < 2) return;
    const timer = window.setTimeout(() => setDebouncedQuery(trimmed), 300);
    return () => window.clearTimeout(timer);
  }, [queryText]);

  const activeQuery = queryText.trim().length >= 2 ? debouncedQuery : "";
  const searchQuery = useQuery({
    queryKey: ["locations", "search", activeQuery],
    queryFn: () => searchLocations(activeQuery),
    enabled: activeQuery.length >= 2,
    retry: false,
  });

  return { activeQuery, searchQuery, resetDebounced: () => setDebouncedQuery("") };
}

function useManualCoordsForm(applySelected: (loc: LocationPayload) => void) {
  const [manualLabel, setManualLabel] = useState("");
  const [manualLat, setManualLat] = useState("");
  const [manualLon, setManualLon] = useState("");
  const [manualError, setManualError] = useState<string | null>(null);

  const handleManualApply = (event: FormEvent) => {
    event.preventDefault();
    setManualError(null);
    const result = validateManualCoords(manualLabel, manualLat, manualLon);
    if ("error" in result) {
      setManualError(result.error);
      return;
    }
    applySelected(result.location);
  };

  return {
    manualLabel,
    setManualLabel,
    manualLat,
    setManualLat,
    manualLon,
    setManualLon,
    manualError,
    handleManualApply,
  };
}

function useGeolocationAction(
  searchInputRef: RefObject<HTMLInputElement | null>,
  applySelected: (loc: LocationPayload) => void
) {
  const [geoMessage, setGeoMessage] = useState<string | null>(null);

  const handleUseMyLocation = () => {
    setGeoMessage(null);
    if (!("geolocation" in navigator)) {
      setGeoMessage("Location access is unavailable in this browser. Search for your city below.");
      searchInputRef.current?.focus();
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(4));
        const lon = Number(pos.coords.longitude.toFixed(4));
        applySelected({
          label: `Current location (${lat.toFixed(2)}, ${lon.toFixed(2)})`,
          lat,
          lon,
          city: null,
          admin1: null,
          admin2: null,
        });
      },
      () => {
        setGeoMessage("Location permission was denied. Search for your city or area below.");
        searchInputRef.current?.focus();
      },
      { timeout: 10000 }
    );
  };

  return { geoMessage, handleUseMyLocation };
}

function buildDefaultSkipPayload(selected: LocationPayload) {
  return {
    members: [{ kind: "adult" as const, count: 1 }],
    location: selected,
    settings: {
      theme: getStoredTheme(),
      commute_mode: "metro" as const,
      ai_enabled: true,
      save_chat: false,
      reduce_motion: getStoredReduceMotion(),
    },
  };
}

function useLocationSave(fromSettings: boolean, setSubmitError: (msg: string | null) => void) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const existingHousehold = useQuery({
    queryKey: ["household"],
    queryFn: fetchHousehold,
    enabled: fromSettings,
    retry: false,
  });

  const saveMutation = useMutation({
    mutationFn: saveHousehold,
    onSuccess: (saved) => {
      queryClient.setQueryData(["household"], saved);
      void navigate(fromSettings ? "/settings" : "/today", { replace: true });
    },
    onError: (err) => {
      setSubmitError(err instanceof Error ? err.message : "Could not save location.");
    },
  });

  return { existingHousehold, saveMutation, navigate };
}

export function useLocationStep(searchInputRef: RefObject<HTMLInputElement | null>) {
  const [searchParams] = useSearchParams();
  const fromSettings = searchParams.get("from") === "settings";
  const { draft, setDraft } = useOutletContext<OnboardingOutletContext>();

  const [queryText, setQueryText] = useState("");
  const [selected, setSelected] = useState<LocationPayload | null>(draft.location);
  const [manualOverride, setManualOverride] = useState<boolean | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const { activeQuery, searchQuery, resetDebounced } = useDebouncedSearchQuery(queryText);
  const { existingHousehold, saveMutation, navigate } = useLocationSave(
    fromSettings,
    setSubmitError
  );
  const showManual = manualOverride ?? searchQuery.isError;

  const applySelected = (loc: LocationPayload) => {
    setSelected(loc);
    setDraft((prev) => ({ ...prev, location: loc }));
    setSubmitError(null);
  };

  const manual = useManualCoordsForm(applySelected);
  const geo = useGeolocationAction(searchInputRef, applySelected);

  const handleSelectResult = (item: GeocodingResult) => {
    applySelected({
      label: item.label,
      lat: item.lat,
      lon: item.lon,
      city: item.city,
      admin1: item.admin1,
      admin2: item.admin2,
    });
  };

  const handleContinue = () => {
    if (!selected) return;
    setDraft((prev) => ({ ...prev, location: selected }));
    if (fromSettings && existingHousehold.data) {
      saveMutation.mutate({
        members: existingHousehold.data.members,
        location: selected,
        settings: existingHousehold.data.settings,
      });
      return;
    }
    void navigate("/welcome/household");
  };

  return {
    fromSettings,
    queryText,
    onQueryChange: (next: string) => {
      setQueryText(next);
      if (next.trim().length < 2) resetDebounced();
    },
    activeQuery,
    searchResults: searchQuery.data,
    isSearching: searchQuery.isFetching,
    isSearchError: searchQuery.isError,
    searchErrorMessage: formatSearchError(searchQuery.error),
    selected,
    showManual,
    toggleManual: () => setManualOverride(!showManual),
    submitError,
    isSaving: saveMutation.isPending,
    handleSelectResult,
    handleContinue,
    handleSkip: () => {
      if (selected) saveMutation.mutate(buildDefaultSkipPayload(selected));
    },
    goBack: () => void navigate(fromSettings ? "/settings" : "/welcome"),
    ...geo,
    ...manual,
  };
}
