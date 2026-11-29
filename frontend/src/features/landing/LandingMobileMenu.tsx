import type { RefObject } from "react";

import { ThemeControl } from "../../components/ThemeControl";
import type { ThemeChoice } from "../../lib/theme";
import type { LandingNavItem } from "./LandingHeader";

export function LandingMobileDrawer({
  navItems,
  activeSection,
  theme,
  firstLinkRef,
  onNavigateSection,
  onThemeChange,
  onOpenPurvai,
  onClose,
}: {
  navItems: readonly LandingNavItem[];
  activeSection: string;
  theme: ThemeChoice;
  firstLinkRef: RefObject<HTMLAnchorElement | null>;
  onNavigateSection: (id: string) => void;
  onThemeChange: (choice: ThemeChoice) => void;
  onOpenPurvai: () => void;
  onClose: () => void;
}) {
  return (
    <div
      id="landing-mobile-menu"
      role="dialog"
      aria-modal="true"
      aria-label="Site navigation"
      className="fixed inset-x-0 top-14 bottom-0 z-30 flex flex-col overflow-y-auto bg-surface px-4 pt-6 pb-[max(1.25rem,env(safe-area-inset-bottom))] sm:top-16 sm:px-6 lg:hidden"
    >
      <nav aria-label="Mobile navigation" className="flex flex-col gap-1">
        {navItems.map((item, idx) => {
          const isActive = activeSection === item.id;
          return (
            <a
              key={item.id}
              ref={idx === 0 ? firstLinkRef : undefined}
              href={item.href}
              onClick={() => {
                onNavigateSection(item.id);
                onClose();
              }}
              aria-current={isActive ? "true" : undefined}
              className={`flex min-h-[44px] items-center justify-between rounded-[6px] px-3 py-2 text-base font-medium no-underline ${
                isActive
                  ? "border-l-2 border-l-primary bg-selected text-text"
                  : "text-text-2 hover:bg-subtle hover:text-text"
              }`}
            >
              <span>{item.label}</span>
            </a>
          );
        })}
      </nav>

      <div className="mt-8 border-t border-border pt-6">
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
