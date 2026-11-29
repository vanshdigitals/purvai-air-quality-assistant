import { Check, Menu, Monitor, Moon, Sun, X } from "lucide-react";
import { useCallback, useRef, useState } from "react";

import type { ThemeChoice } from "../../lib/theme";
import { LandingMobileDrawer } from "./LandingMobileMenu";
import {
  useDesktopBreakpoint,
  useMobileDrawerFocus,
  useScrollElevation,
  useThemeMenuDismiss,
} from "./useLandingHeaderState";

export interface LandingNavItem {
  id: string;
  label: string;
  href: string;
}

export const LANDING_NAV_ITEMS: readonly LandingNavItem[] = [
  { id: "how-it-works", label: "How it works", href: "#how-it-works" },
  { id: "your-day", label: "Your day", href: "#your-day" },
  { id: "ai-safety", label: "AI safety", href: "#ai-safety" },
  { id: "data-and-privacy", label: "Data and privacy", href: "#data-and-privacy" },
];

const THEME_OPTIONS: readonly { value: ThemeChoice; label: string }[] = [
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
  { value: "system", label: "System" },
];

interface LandingHeaderProps {
  activeSection: string;
  showContextualCta: boolean;
  onOpenPurvai: () => void;
  onNavigateSection: (id: string) => void;
  theme: ThemeChoice;
  onThemeChange: (choice: ThemeChoice) => void;
}

function ThemeIcon({ theme }: { theme: ThemeChoice }) {
  if (theme === "dark") return <Moon size={18} aria-hidden />;
  if (theme === "light") return <Sun size={18} aria-hidden />;
  return <Monitor size={18} aria-hidden />;
}

function DesktopNavLinks({
  activeSection,
  onNavigateSection,
}: {
  activeSection: string;
  onNavigateSection: (id: string) => void;
}) {
  return (
    <nav aria-label="Primary" className="hidden lg:flex lg:items-center lg:gap-7">
      {LANDING_NAV_ITEMS.map((item) => {
        const isActive = activeSection === item.id;
        return (
          <a
            key={item.id}
            href={item.href}
            onClick={() => onNavigateSection(item.id)}
            aria-current={isActive ? "true" : undefined}
            className={`relative inline-flex min-h-[44px] items-center whitespace-nowrap text-sm font-medium no-underline transition-colors duration-150 ${
              isActive ? "text-text" : "text-text-2 hover:text-text"
            }`}
          >
            <span>{item.label}</span>
            {isActive && (
              <span
                aria-hidden="true"
                className="absolute inset-x-0 bottom-1.5 h-[2px] rounded-full bg-primary"
              />
            )}
          </a>
        );
      })}
    </nav>
  );
}

function DesktopThemeMenu({
  theme,
  onThemeChange,
}: {
  theme: ThemeChoice;
  onThemeChange: (choice: ThemeChoice) => void;
}) {
  const [open, setOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const close = useCallback(() => setOpen(false), []);
  useThemeMenuDismiss(open, menuRef, triggerRef, close);

  return (
    <div ref={menuRef} className="relative hidden lg:block">
      <button
        ref={triggerRef}
        type="button"
        aria-label="Appearance"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((prev) => !prev)}
        className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-[6px] border border-transparent text-text-2 transition-colors duration-150 hover:bg-subtle hover:text-text"
      >
        <ThemeIcon theme={theme} />
      </button>

      {open && (
        <div
          role="menu"
          aria-label="Appearance"
          className="purvai-card absolute right-0 top-full z-50 mt-1.5 w-40 p-1.5"
        >
          <div className="px-2.5 py-1 text-xs font-medium text-muted">Appearance</div>
          {THEME_OPTIONS.map((opt) => {
            const selected = theme === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                role="menuitemradio"
                aria-checked={selected}
                onClick={() => {
                  onThemeChange(opt.value);
                  setOpen(false);
                  triggerRef.current?.focus();
                }}
                className={`flex min-h-[44px] w-full items-center justify-between rounded-[6px] px-2.5 text-left text-sm transition-colors duration-150 ${
                  selected
                    ? "bg-selected font-medium text-text"
                    : "text-text-2 hover:bg-subtle hover:text-text"
                }`}
              >
                <span>{opt.label}</span>
                {selected && <Check size={16} className="text-primary" aria-hidden />}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

function ContextualCtaButton({
  visible,
  onOpenPurvai,
}: {
  visible: boolean;
  onOpenPurvai: () => void;
}) {
  return (
    <div className="inline-flex items-center">
      <button
        type="button"
        onClick={onOpenPurvai}
        aria-hidden={!visible ? true : undefined}
        tabIndex={visible ? 0 : -1}
        className={`purvai-btn purvai-btn-primary whitespace-nowrap px-3.5 text-sm transition-opacity duration-150 sm:px-4 ${
          visible ? "opacity-100" : "pointer-events-none opacity-0"
        }`}
      >
        Open Purvai
      </button>
    </div>
  );
}

export function LandingHeader({
  activeSection,
  showContextualCta,
  onOpenPurvai,
  onNavigateSection,
  theme,
  onThemeChange,
}: LandingHeaderProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const scrolled = useScrollElevation();
  const closeMobile = useCallback(() => setMobileMenuOpen(false), []);
  const isDesktop = useDesktopBreakpoint(closeMobile);

  const mobileToggleRef = useRef<HTMLButtonElement>(null);
  const firstMobileLinkRef = useRef<HTMLAnchorElement>(null);
  const wasMobileOpenRef = useRef(false);
  useMobileDrawerFocus(
    mobileMenuOpen,
    firstMobileLinkRef,
    mobileToggleRef,
    wasMobileOpenRef,
    closeMobile
  );

  const headerElevated = scrolled || mobileMenuOpen;
  const headerCtaVisible = isDesktop || showContextualCta;

  return (
    <>
      <header
        className={`sticky top-0 z-40 h-14 border-b transition-colors duration-150 sm:h-16 ${
          headerElevated ? "border-border bg-surface" : "border-transparent bg-transparent"
        }`}
      >
        <div className="mx-auto grid h-full max-w-[1200px] grid-cols-[1fr_auto] items-center gap-3 px-4 sm:px-6 lg:grid-cols-[1fr_auto_1fr] lg:px-8">
          <div className="flex items-center justify-self-start">
            <a
              href="#top"
              className="inline-flex min-h-[44px] items-center font-heading text-lg font-semibold tracking-tight text-primary no-underline"
            >
              Purvai
            </a>
          </div>

          <DesktopNavLinks activeSection={activeSection} onNavigateSection={onNavigateSection} />

          <div className="flex items-center justify-end gap-2 justify-self-end sm:gap-3">
            <DesktopThemeMenu theme={theme} onThemeChange={onThemeChange} />
            <ContextualCtaButton visible={headerCtaVisible} onOpenPurvai={onOpenPurvai} />

            <button
              ref={mobileToggleRef}
              type="button"
              aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
              aria-expanded={mobileMenuOpen}
              aria-controls="landing-mobile-menu"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-[6px] border border-border bg-surface text-text lg:hidden"
            >
              {mobileMenuOpen ? <X size={20} aria-hidden /> : <Menu size={20} aria-hidden />}
            </button>
          </div>
        </div>
      </header>

      {mobileMenuOpen && (
        <LandingMobileDrawer
          navItems={LANDING_NAV_ITEMS}
          activeSection={activeSection}
          theme={theme}
          firstLinkRef={firstMobileLinkRef}
          onNavigateSection={onNavigateSection}
          onThemeChange={onThemeChange}
          onOpenPurvai={onOpenPurvai}
          onClose={closeMobile}
        />
      )}
    </>
  );
}
