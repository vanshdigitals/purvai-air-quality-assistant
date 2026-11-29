import {
  AppearanceSection,
  AssistantPreferencesSection,
  CreditsSection,
  LocationHouseholdSection,
} from "./SettingsSections";
import { useSettingsSync } from "./useSettingsSync";

export default function SettingsPage() {
  const s = useSettingsSync();

  return (
    <div className="max-w-[720px] space-y-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="space-y-1">
          <h1>Settings</h1>
          <p className="text-text-2">Manage appearance, location, and household preferences.</p>
        </div>
        {s.saveMessage && (
          <span role="status" className="text-xs font-medium text-success">
            {s.saveMessage}
          </span>
        )}
      </div>

      <AppearanceSection
        theme={s.theme}
        reduceMotion={s.reduceMotion}
        onThemeChange={s.handleThemeChange}
        onToggleReduceMotion={s.handleReduceMotionToggle}
      />

      <LocationHouseholdSection
        locationLabel={s.locationLabel}
        householdSummary={s.householdSummary}
      />

      <AssistantPreferencesSection
        aiAvailable={s.aiAvailable}
        aiEnabled={s.aiEnabled}
        saveChat={s.saveChat}
        onToggleAi={s.handleAiToggle}
        onToggleSaveChat={s.handleSaveChatToggle}
      />

      <CreditsSection />
    </div>
  );
}
