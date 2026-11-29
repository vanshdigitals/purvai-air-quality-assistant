import type { RefObject } from "react";

import { ThemeControl } from "../../components/ThemeControl";
import type { ThemeChoice } from "../../lib/theme";

export function LandingMobileDrawer({
  theme,
  drawerRef,
  onThemeChange,
  onOpenPurvai,
  onClose,
}: {
  theme: ThemeChoice;
  drawerRef: RefObject<HTMLDivElement | null>;
  onThemeChange: (choice: ThemeChoice) => void;
  onOpenPurvai: () => void;
  onClose: () => void;
}) {
  return (
    <div
      ref={drawerRef}
      id="landing-mobile-menu"
      role="dialog"
      aria-modal="true"
      aria-label="Site navigation"
      tabIndex={-1}
      className="fixed inset-x-0 top-14 bottom-0 z-30 flex flex-col overflow-y-auto bg-surface px-4 pt-6 pb-[max(1.25rem,env(safe-area-inset-bottom))] outline-none sm:top-16 sm:px-6 lg:hidden"
    >
      <div className="pt-2">
        <div className="mb-3 text-sm font-medium text-text-2">Appearance</div>
        <ThemeControl value={theme} onChange={onThemeChange} />
      </div>

      <div className="mt-auto pt-8">
        <button
          type="button"
          onClick={() => {
            onClose();
            onOpenPurvai();
          }}
          className="purvai-btn purvai-btn-primary w-full"
        >
          Open Purvai
        </button>
      </div>
    </div>
  );
}
