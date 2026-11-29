import { LocateFixed } from "lucide-react";
import { useEffect, useRef, type RefObject } from "react";

import type { LocationPayload } from "../../lib/api";
import {
  LocationActionBar,
  LocationSearchSection,
  ManualCoordinatesForm,
} from "./LocationSections";
import { OnboardingFrame } from "./OnboardingLayout";
import { useLocationStep } from "./useLocationStep";

function LocationStepHeader({
  fromSettings,
  headingRef,
}: {
  fromSettings: boolean;
  headingRef: RefObject<HTMLHeadingElement | null>;
}) {
  return (
    <div className="space-y-2">
      <h1 ref={headingRef} tabIndex={-1} className="outline-none">
        {fromSettings ? "Change primary location" : "Where are you checking air quality?"}
      </h1>
      <p className="text-text-2">
        Use GPS or search for an Indian city or neighbourhood. Coordinates are rounded before
        caching.
      </p>
    </div>
  );
}

function SelectedLocationBanner({ selected }: { selected: LocationPayload | null }) {
  if (!selected) return null;
  return (
    <div className="rounded-[6px] border border-selected-border bg-selected px-4 py-3 text-sm">
      <span className="font-medium">Selected:</span> {selected.label}{" "}
      <span className="tabular-data text-text-2">
        ({selected.lat.toFixed(4)}, {selected.lon.toFixed(4)})
      </span>
    </div>
  );
}

export default function LocationStepPage() {
  const headingRef = useRef<HTMLHeadingElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const step = useLocationStep(searchInputRef);

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  return (
    <OnboardingFrame step={step.fromSettings ? 1 : 2} totalSteps={step.fromSettings ? 1 : 4}>
      <div className="space-y-6">
        <LocationStepHeader fromSettings={step.fromSettings} headingRef={headingRef} />

        <div className="purvai-card space-y-5 p-6">
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={step.handleUseMyLocation}
              className="purvai-btn purvai-btn-secondary"
            >
              <LocateFixed size={18} aria-hidden />
              <span>Use my location</span>
            </button>

            <button
              type="button"
              onClick={step.toggleManual}
              className="purvai-btn purvai-btn-ghost"
            >
              {step.showManual ? "Hide manual coordinates" : "Enter coordinates manually"}
            </button>
          </div>

          {step.geoMessage && (
            <p role="status" className="rounded-[6px] bg-info-tint px-3 py-2 text-sm text-info">
              {step.geoMessage}
            </p>
          )}

          <LocationSearchSection
            queryText={step.queryText}
            activeQuery={step.activeQuery}
            isSearching={step.isSearching}
            isSearchError={step.isSearchError}
            searchErrorMessage={step.searchErrorMessage}
            results={step.searchResults}
            selected={step.selected}
            searchInputRef={searchInputRef}
            onQueryChange={step.onQueryChange}
            onSelectResult={step.handleSelectResult}
          />

          {step.showManual && (
            <ManualCoordinatesForm
              label={step.manualLabel}
              lat={step.manualLat}
              lon={step.manualLon}
              error={step.manualError}
              onLabelChange={step.setManualLabel}
              onLatChange={step.setManualLat}
              onLonChange={step.setManualLon}
              onSubmit={step.handleManualApply}
            />
          )}

          <SelectedLocationBanner selected={step.selected} />

          {step.submitError && (
            <p role="alert" className="text-sm text-danger">
              {step.submitError}
            </p>
          )}

          <LocationActionBar
            fromSettings={step.fromSettings}
            hasSelected={Boolean(step.selected)}
            isSaving={step.isSaving}
            onContinue={step.handleContinue}
            onSkip={step.handleSkip}
            onBack={step.goBack}
          />
        </div>
      </div>
    </OnboardingFrame>
  );
}
