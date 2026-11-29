import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Minus, Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate, useOutletContext, useSearchParams } from "react-router";

import {
  fetchHealth,
  fetchHousehold,
  saveHousehold,
  type MemberInput,
  type MemberKind,
} from "../../lib/api";
import { OnboardingFrame, type OnboardingOutletContext } from "./OnboardingLayout";

type SensitiveKind = Exclude<MemberKind, "adult">;

interface SensitiveFlagOption {
  kind: SensitiveKind;
  label: string;
  description: string;
}

const FLAG_OPTIONS: readonly SensitiveFlagOption[] = [
  {
    kind: "child_u12",
    label: "Child under 12",
    description: "Escalates safety advice one category earlier.",
  },
  {
    kind: "adult_65p",
    label: "Adult over 65",
    description: "Earlier indoor precautions and symptom checks.",
  },
  {
    kind: "heart_lung",
    label: "Heart or lung condition",
    description: "Includes asthma, COPD, or cardiac sensitivity.",
  },
  {
    kind: "outdoor_worker",
    label: "Works outdoors",
    description: "Adds mask and indoor-break guidance from Poor AQI.",
  },
];

function buildMemberList(adultCount: number, flags: Record<SensitiveKind, boolean>): MemberInput[] {
  const list: MemberInput[] = [{ kind: "adult", count: adultCount }];
  for (const opt of FLAG_OPTIONS) {
    if (flags[opt.kind]) list.push({ kind: opt.kind, count: 1 });
  }
  return list;
}

function getInitialFlags(members: MemberInput[]): Record<SensitiveKind, boolean> {
  const has = (kind: SensitiveKind) => members.some((m) => m.kind === kind && m.count > 0);
  return {
    child_u12: has("child_u12"),
    adult_65p: has("adult_65p"),
    heart_lung: has("heart_lung"),
    outdoor_worker: has("outdoor_worker"),
  };
}

function SensitiveFlagsGrid({
  flags,
  onToggle,
}: {
  flags: Record<SensitiveKind, boolean>;
  onToggle: (kind: SensitiveKind, checked: boolean) => void;
}) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
      {FLAG_OPTIONS.map((option) => {
        const checked = flags[option.kind];
        const inputId = `flag-${option.kind}`;
        return (
          <label
            key={option.kind}
            htmlFor={inputId}
            data-selected={checked}
            className="purvai-choice-card items-start"
          >
            <input
              id={inputId}
              type="checkbox"
              checked={checked}
              onChange={(e) => onToggle(option.kind, e.target.checked)}
              className="sr-only"
            />
            <div className="space-y-0.5">
              <div className="font-heading text-sm font-medium text-text">{option.label}</div>
              <div className="text-xs text-text-2">{option.description}</div>
            </div>
            <span
              aria-hidden
              className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded border ${
                checked
                  ? "border-primary bg-primary text-on-primary"
                  : "border-input-border bg-surface"
              }`}
            >
              {checked && <Check size={14} />}
            </span>
          </label>
        );
      })}
    </div>
  );
}

function AdultCountStepper({
  adultCount,
  totalSelected,
  onDecrement,
  onIncrement,
}: {
  adultCount: number;
  totalSelected: number;
  onDecrement: () => void;
  onIncrement: () => void;
}) {
  return (
    <div className="flex items-center justify-between border-t border-border pt-4">
      <div>
        <div className="font-heading text-sm font-medium text-text">Adults</div>
        <div className="text-xs text-text-2">General adults in your home</div>
      </div>

      <div className="flex items-center gap-3">
        <button
          type="button"
          aria-label="Decrease adults"
          disabled={adultCount <= 0 || (adultCount === 1 && totalSelected === 1)}
          onClick={onDecrement}
          className="purvai-btn purvai-btn-secondary min-w-[44px] px-0"
        >
          <Minus size={18} aria-hidden />
        </button>
        <span
          aria-live="polite"
          className="tabular-data min-w-[2ch] text-center text-base font-semibold"
        >
          {adultCount}
        </span>
        <button
          type="button"
          aria-label="Increase adults"
          disabled={adultCount >= 20}
          onClick={onIncrement}
          className="purvai-btn purvai-btn-secondary min-w-[44px] px-0"
        >
          <Plus size={18} aria-hidden />
        </button>
      </div>
    </div>
  );
}

function useHouseholdStepState(fromSettings: boolean) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { draft, setDraft } = useOutletContext<OnboardingOutletContext>();

  const healthQuery = useQuery({ queryKey: ["health"], queryFn: fetchHealth });
  const existingHousehold = useQuery({
    queryKey: ["household"],
    queryFn: fetchHousehold,
    enabled: fromSettings,
    retry: false,
  });

  const initialMembers =
    fromSettings && existingHousehold.data ? existingHousehold.data.members : draft.members;

  const [adultCount, setAdultCount] = useState<number>(
    () => initialMembers.find((m) => m.kind === "adult")?.count ?? 1
  );
  const [flags, setFlags] = useState<Record<SensitiveKind, boolean>>(() =>
    getInitialFlags(initialMembers)
  );
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!fromSettings && !draft.location) void navigate("/welcome/location", { replace: true });
  }, [draft.location, fromSettings, navigate]);

  const saveMutation = useMutation({
    mutationFn: saveHousehold,
    onSuccess: (saved) => {
      queryClient.setQueryData(["household"], saved);
      void navigate("/settings", { replace: true });
    },
    onError: (err) => setErrorMsg(err instanceof Error ? err.message : "Could not save household."),
  });

  const totalSelected = adultCount + Object.values(flags).filter(Boolean).length;

  const handleContinue = () => {
    if (totalSelected < 1) {
      setErrorMsg("Select at least one household member.");
      return;
    }
    const members = buildMemberList(adultCount, flags);
    setDraft((prev) => ({ ...prev, members }));
    if (fromSettings && existingHousehold.data) {
      saveMutation.mutate({
        members,
        location: existingHousehold.data.location,
        settings: existingHousehold.data.settings,
      });
      return;
    }
    void navigate("/welcome/commute");
  };

  return {
    adultCount,
    setAdultCount,
    flags,
    setFlags,
    errorMsg,
    setErrorMsg,
    totalSelected,
    isDemo: healthQuery.data?.mode === "demo",
    isSaving: saveMutation.isPending,
    handleContinue,
    goBack: () => void navigate(fromSettings ? "/settings" : "/welcome/location"),
  };
}

export default function HouseholdStepPage() {
  const [searchParams] = useSearchParams();
  const fromSettings = searchParams.get("from") === "settings";
  const headingRef = useRef<HTMLHeadingElement>(null);
  const state = useHouseholdStepState(fromSettings);

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  return (
    <OnboardingFrame step={fromSettings ? 1 : 3} totalSteps={fromSettings ? 1 : 4}>
      <div className="space-y-6">
        <div className="space-y-2">
          <h1 ref={headingRef} tabIndex={-1} className="outline-none">
            {fromSettings ? "Edit household" : "Who lives in your household?"}
          </h1>
          <p className="text-text-2">
            {state.isDemo ? "Demo data is deleted after 24 hours." : "This stays on your device."}
          </p>
        </div>

        <div className="purvai-card space-y-6 p-6">
          <SensitiveFlagsGrid
            flags={state.flags}
            onToggle={(kind, checked) => {
              state.setErrorMsg(null);
              state.setFlags((prev) => ({ ...prev, [kind]: checked }));
            }}
          />
          <AdultCountStepper
            adultCount={state.adultCount}
            totalSelected={state.totalSelected}
            onDecrement={() => state.setAdultCount((c) => Math.max(0, c - 1))}
            onIncrement={() => state.setAdultCount((c) => Math.min(20, c + 1))}
          />
          {state.errorMsg && (
            <p role="alert" className="text-sm text-danger">
              {state.errorMsg}
            </p>
          )}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <button
              type="button"
              disabled={state.isSaving}
              onClick={state.handleContinue}
              className="purvai-btn purvai-btn-primary"
            >
              {fromSettings ? "Save household" : "Continue"}
            </button>
            <button
              type="button"
              onClick={state.goBack}
              className="purvai-btn purvai-btn-secondary"
            >
              Back
            </button>
          </div>
        </div>
      </div>
    </OnboardingFrame>
  );
}
