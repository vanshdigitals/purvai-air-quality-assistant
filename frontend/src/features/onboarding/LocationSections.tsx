import { AlertCircle, Check, Search } from "lucide-react";
import type { FormEvent, RefObject } from "react";

import type { GeocodingResult, LocationPayload } from "../../lib/api";

function SearchResultsList({
  results,
  selected,
  onSelect,
}: {
  results: GeocodingResult[];
  selected: LocationPayload | null;
  onSelect: (item: GeocodingResult) => void;
}) {
  return (
    <div role="radiogroup" aria-label="Search results" className="space-y-2">
      {results.map((item) => {
        const isSelected =
          selected?.label === item.label &&
          selected?.lat === item.lat &&
          selected?.lon === item.lon;
        return (
          <button
            key={`${item.label}-${item.lat}-${item.lon}`}
            type="button"
            role="radio"
            aria-checked={isSelected}
            data-selected={isSelected}
            onClick={() => onSelect(item)}
            className="purvai-choice-card w-full text-left"
          >
            <div>
              <div className="font-medium text-text">{item.label}</div>
              <div className="tabular-data text-xs text-muted">
                {item.lat.toFixed(4)}, {item.lon.toFixed(4)}
                {item.nearest_station_km !== null
                  ? ` · Nearest CPCB station ${item.nearest_station_km} km`
                  : ""}
              </div>
            </div>
            {isSelected && <Check size={18} className="shrink-0 text-primary" aria-hidden />}
          </button>
        );
      })}
    </div>
  );
}

export function LocationSearchSection({
  queryText,
  activeQuery,
  isSearching,
  isSearchError,
  searchErrorMessage,
  results,
  selected,
  searchInputRef,
  onQueryChange,
  onSelectResult,
}: {
  queryText: string;
  activeQuery: string;
  isSearching: boolean;
  isSearchError: boolean;
  searchErrorMessage: string;
  results: GeocodingResult[] | undefined;
  selected: LocationPayload | null;
  searchInputRef: RefObject<HTMLInputElement | null>;
  onQueryChange: (val: string) => void;
  onSelectResult: (item: GeocodingResult) => void;
}) {
  const showEmpty = Boolean(results && results.length === 0 && activeQuery.length >= 2);
  const showResults = Boolean(results && results.length > 0);

  return (
    <>
      <div className="space-y-1.5">
        <label htmlFor="location-search" className="block text-sm font-medium text-text">
          Search city or neighbourhood
        </label>
        <div className="relative">
          <Search
            size={18}
            aria-hidden
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted"
          />
          <input
            ref={searchInputRef}
            id="location-search"
            type="search"
            value={queryText}
            onChange={(e) => onQueryChange(e.target.value)}
            placeholder="Type at least 2 characters, e.g. Noida"
            className="purvai-input pl-10"
          />
        </div>
      </div>

      {isSearching && (
        <p aria-live="polite" className="text-sm text-muted">
          Searching locations...
        </p>
      )}

      {isSearchError && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-[6px] border border-danger bg-danger-tint p-3 text-sm text-danger"
        >
          <AlertCircle size={18} className="mt-0.5 shrink-0" aria-hidden />
          <span>{searchErrorMessage}</span>
        </div>
      )}

      {showEmpty && (
        <p className="text-sm text-text-2">
          No matching places found in India. Try another name or enter coordinates manually.
        </p>
      )}

      {showResults && results && (
        <SearchResultsList results={results} selected={selected} onSelect={onSelectResult} />
      )}
    </>
  );
}

export function ManualCoordinatesForm({
  label,
  lat,
  lon,
  error,
  onLabelChange,
  onLatChange,
  onLonChange,
  onSubmit,
}: {
  label: string;
  lat: string;
  lon: string;
  error: string | null;
  onLabelChange: (v: string) => void;
  onLatChange: (v: string) => void;
  onLonChange: (v: string) => void;
  onSubmit: (e: FormEvent) => void;
}) {
  return (
    <form onSubmit={onSubmit} className="space-y-4 border-t border-border pt-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div>
          <label htmlFor="manual-label" className="mb-1 block text-sm font-medium">
            Place label
          </label>
          <input
            id="manual-label"
            type="text"
            value={label}
            onChange={(e) => onLabelChange(e.target.value)}
            placeholder="Sector 62, Noida"
            className="purvai-input"
          />
        </div>
        <div>
          <label htmlFor="manual-lat" className="mb-1 block text-sm font-medium">
            Latitude
          </label>
          <input
            id="manual-lat"
            type="number"
            step="0.0001"
            value={lat}
            onChange={(e) => onLatChange(e.target.value)}
            placeholder="28.6271"
            className="purvai-input tabular-data"
          />
        </div>
        <div>
          <label htmlFor="manual-lon" className="mb-1 block text-sm font-medium">
            Longitude
          </label>
          <input
            id="manual-lon"
            type="number"
            step="0.0001"
            value={lon}
            onChange={(e) => onLonChange(e.target.value)}
            placeholder="77.3716"
            className="purvai-input tabular-data"
          />
        </div>
      </div>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
      <button type="submit" className="purvai-btn purvai-btn-secondary">
        Use these coordinates
      </button>
    </form>
  );
}

export function LocationActionBar({
  fromSettings,
  hasSelected,
  isSaving,
  onContinue,
  onSkip,
  onBack,
}: {
  fromSettings: boolean;
  hasSelected: boolean;
  isSaving: boolean;
  onContinue: () => void;
  onSkip: () => void;
  onBack: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          disabled={!hasSelected || isSaving}
          onClick={onContinue}
          className="purvai-btn purvai-btn-primary"
        >
          {fromSettings ? "Save location" : "Continue"}
        </button>

        {!fromSettings && hasSelected && (
          <button
            type="button"
            disabled={isSaving}
            onClick={onSkip}
            className="purvai-btn purvai-btn-ghost"
          >
            Skip for now
          </button>
        )}
      </div>

      <button type="button" onClick={onBack} className="purvai-btn purvai-btn-secondary">
        Back
      </button>
    </div>
  );
}
