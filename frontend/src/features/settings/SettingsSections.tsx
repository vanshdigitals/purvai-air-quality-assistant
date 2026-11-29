import { Link } from "react-router";

import { ThemeControl } from "../../components/ThemeControl";
import type { ThemeChoice } from "../../lib/theme";

interface SwitchRowProps {
  label: string;
  description: string;
  checked: boolean;
  disabled?: boolean;
  onToggle: () => void;
  borderTop?: boolean;
}

function SettingsSwitchRow({
  label,
  description,
  checked,
  disabled = false,
  onToggle,
  borderTop = false,
}: SwitchRowProps) {
  return (
    <div
      className={`flex items-center justify-between gap-4 ${
        borderTop ? "border-t border-border pt-4" : ""
      }`}
    >
      <div>
        <div className="font-heading text-sm font-medium text-text">{label}</div>
        <div className="text-xs text-text-2">{description}</div>
      </div>

      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        disabled={disabled}
        onClick={onToggle}
        className={`purvai-btn min-w-[76px] ${
          checked ? "purvai-btn-primary" : "purvai-btn-secondary"
        }`}
      >
        {checked ? "On" : "Off"}
      </button>
    </div>
  );
}

export function AppearanceSection({
  theme,
  reduceMotion,
  onThemeChange,
  onToggleReduceMotion,
}: {
  theme: ThemeChoice;
  reduceMotion: boolean;
  onThemeChange: (next: ThemeChoice) => void;
  onToggleReduceMotion: () => void;
}) {
  return (
    <section aria-labelledby="appearance-heading" className="purvai-card space-y-5 p-6">
      <div className="space-y-1">
        <h2 id="appearance-heading" className="text-lg font-semibold">
          Appearance
        </h2>
        <p className="text-sm text-text-2">
          Choose Light, Dark, or follow your device setting with System.
        </p>
      </div>

      <ThemeControl value={theme} onChange={onThemeChange} />

      <SettingsSwitchRow
        label="Reduce motion"
        description="Disable transitions and button press scaling across Purvai."
        checked={reduceMotion}
        onToggle={onToggleReduceMotion}
        borderTop
      />
    </section>
  );
}

export function LocationHouseholdSection({
  locationLabel,
  householdSummary,
}: {
  locationLabel: string;
  householdSummary: string;
}) {
  return (
    <section aria-labelledby="profile-heading" className="purvai-card space-y-4 p-6">
      <h2 id="profile-heading" className="text-lg font-semibold">
        Location &amp; household
      </h2>

      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
        <div>
          <div className="text-xs font-medium text-muted">Primary location</div>
          <div className="text-sm font-medium text-text">{locationLabel}</div>
        </div>
        <Link to="/welcome/location?from=settings" className="purvai-btn purvai-btn-secondary">
          Change
        </Link>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-xs font-medium text-muted">Household members</div>
          <div className="text-sm font-medium text-text">{householdSummary}</div>
        </div>
        <Link to="/welcome/household?from=settings" className="purvai-btn purvai-btn-secondary">
          Edit
        </Link>
      </div>
    </section>
  );
}

export function AssistantPreferencesSection({
  aiAvailable,
  aiEnabled,
  saveChat,
  onToggleAi,
  onToggleSaveChat,
}: {
  aiAvailable: boolean;
  aiEnabled: boolean;
  saveChat: boolean;
  onToggleAi: () => void;
  onToggleSaveChat: () => void;
}) {
  const aiDesc = aiAvailable
    ? "Use Gemini or Groq to reword plans and answer Ask Purvai questions."
    : "AI is not set up on this server. Standard advice is used.";

  return (
    <section aria-labelledby="ai-settings-heading" className="purvai-card space-y-4 p-6">
      <h2 id="ai-settings-heading" className="text-lg font-semibold">
        Assistant preferences
      </h2>

      <div className="space-y-2">
        <SettingsSwitchRow
          label="AI personalisation"
          description={aiDesc}
          checked={aiAvailable && aiEnabled}
          disabled={!aiAvailable}
          onToggle={onToggleAi}
        />
        <p className="text-xs text-muted">
          Questions are sent to Google Gemini, or Groq as a backup, with air data, your city name
          and household flags only. No name, address or exact location is sent. Free-tier requests
          may be reviewed by people.
        </p>
      </div>

      <SettingsSwitchRow
        label="Save chat history"
        description="Off by default. Store Ask Purvai messages on this device only when enabled."
        checked={saveChat}
        onToggle={onToggleSaveChat}
        borderTop
      />
    </section>
  );
}

export function CreditsSection() {
  return (
    <section aria-labelledby="credits-heading" className="purvai-card space-y-2 p-6">
      <h2 id="credits-heading" className="text-lg font-semibold">
        Data sources and credits
      </h2>
      <ul className="space-y-1.5 text-sm text-text-2">
        <li>CPCB via data.gov.in — Government Open Data Licence (GODL-India).</li>
        <li>Open-Meteo Air Quality &amp; Geocoding (CAMS) — CC BY 4.0.</li>
      </ul>
    </section>
  );
}
