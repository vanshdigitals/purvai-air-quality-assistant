import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { fetchHealth, fetchHousehold, saveHousehold, type HouseholdResponse } from "../../lib/api";
import {
  applyReduceMotionToDocument,
  applyThemeToDocument,
  getStoredReduceMotion,
  getStoredTheme,
  setThemePreference,
  type ThemeChoice,
} from "../../lib/theme";

const MEMBER_LABELS: Record<string, string> = {
  adult: "Adults",
  child_u12: "Child under 12",
  adult_65p: "Adult over 65",
  heart_lung: "Heart or lung condition",
  outdoor_worker: "Works outdoors",
};

function formatHouseholdSummary(hh: HouseholdResponse | undefined): string {
  if (!hh) return "Not set";
  return hh.members
    .filter((m) => m.count > 0)
    .map((m) => `${m.count} ${MEMBER_LABELS[m.kind] ?? m.kind}`)
    .join(" · ");
}

function useSystemThemeSync(theme: ThemeChoice) {
  useEffect(() => {
    if (theme !== "system" || typeof window.matchMedia !== "function") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const listener = () => applyThemeToDocument("system");
    media.addEventListener("change", listener);
    return () => media.removeEventListener("change", listener);
  }, [theme]);
}

function resolveSetting<T>(override: T | null, saved: T | undefined, fallback: T): T {
  if (override !== null) return override;
  return saved !== undefined ? saved : fallback;
}

function deriveActiveSettings(
  hh: HouseholdResponse | undefined,
  aiAvailableFlag: boolean | undefined,
  overrides: {
    theme: ThemeChoice | null;
    reduceMotion: boolean | null;
    aiEnabled: boolean | null;
    saveChat: boolean | null;
  }
) {
  const saved = hh ? hh.settings : undefined;
  return {
    theme: resolveSetting(overrides.theme, saved?.theme, getStoredTheme()),
    reduceMotion: resolveSetting(
      overrides.reduceMotion,
      saved?.reduce_motion,
      getStoredReduceMotion()
    ),
    aiEnabled: resolveSetting(overrides.aiEnabled, saved?.ai_enabled, true),
    saveChat: resolveSetting(overrides.saveChat, saved?.save_chat, false),
    aiAvailable: Boolean(aiAvailableFlag),
    locationLabel: hh ? hh.location.label : "Not configured",
    householdSummary: formatHouseholdSummary(hh),
  };
}

export function useSettingsSync() {
  const queryClient = useQueryClient();
  const householdQuery = useQuery({
    queryKey: ["household"],
    queryFn: fetchHousehold,
    retry: false,
  });
  const healthQuery = useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
    retry: false,
  });

  const [themeOverride, setThemeOverride] = useState<ThemeChoice | null>(null);
  const [reduceMotionOverride, setReduceMotionOverride] = useState<boolean | null>(null);
  const [aiEnabledOverride, setAiEnabledOverride] = useState<boolean | null>(null);
  const [saveChatOverride, setSaveChatOverride] = useState<boolean | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  const hh = householdQuery.data;
  const derived = deriveActiveSettings(hh, healthQuery.data?.ai_available, {
    theme: themeOverride,
    reduceMotion: reduceMotionOverride,
    aiEnabled: aiEnabledOverride,
    saveChat: saveChatOverride,
  });

  useSystemThemeSync(derived.theme);

  const updateMutation = useMutation({
    mutationFn: saveHousehold,
    onSuccess: (saved: HouseholdResponse) => {
      queryClient.setQueryData(["household"], saved);
      setThemeOverride(null);
      setReduceMotionOverride(null);
      setAiEnabledOverride(null);
      setSaveChatOverride(null);
      setSaveMessage("Saved");
    },
  });

  const persist = (overrides: Partial<HouseholdResponse["settings"]>) => {
    if (!hh) return;
    setSaveMessage(null);
    updateMutation.mutate({
      members: hh.members,
      location: hh.location,
      settings: {
        ...hh.settings,
        theme: derived.theme,
        reduce_motion: derived.reduceMotion,
        ai_enabled: derived.aiEnabled,
        save_chat: derived.saveChat,
        ...overrides,
      },
    });
  };

  return {
    ...derived,
    saveMessage,
    handleThemeChange: (next: ThemeChoice) => {
      setThemeOverride(next);
      setThemePreference(next);
      persist({ theme: next });
    },
    handleReduceMotionToggle: () => {
      const next = !derived.reduceMotion;
      setReduceMotionOverride(next);
      applyReduceMotionToDocument(next);
      persist({ reduce_motion: next });
    },
    handleAiToggle: () => {
      const next = !derived.aiEnabled;
      setAiEnabledOverride(next);
      persist({ ai_enabled: next });
    },
    handleSaveChatToggle: () => {
      const next = !derived.saveChat;
      setSaveChatOverride(next);
      persist({ save_chat: next });
    },
  };
}
