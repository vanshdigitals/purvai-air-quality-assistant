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

const THEME_OPTIONS: readonly { value: ThemeChoice; label: string }[] = [
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
  { value: "system", label: "System" },
];

interface LandingHeaderProps {
  showContextualCta: boolean;
  onOpenPurvai: () => void;
  theme: ThemeChoice;
  onThemeChange: (choice: ThemeChoice) => void;
}

function ThemeIcon({ theme }: { theme: ThemeChoice }) {
  if (theme === "dark") return <Moon size={18} aria-hidden />;
  if (theme === "light") return <Sun size={18} aria-hidden />;
  return <Monitor size={18} aria-hidden />;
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
  showContextualCta,
  onOpenPurvai,
  theme,
  onThemeChange,
}: LandingHeaderProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const scrolled = useScrollElevation();
  const closeMobile = useCallback(() => setMobileMenuOpen(false), []);
  const isDesktop = useDesktopBreakpoint(closeMobile);

  const mobileToggleRef = useRef<HTMLButtonElement>(null);
  const drawerRef = useRef<HTMLDivElement>(null);
  const wasMobileOpenRef = useRef(false);
  useMobileDrawerFocus(mobileMenuOpen, drawerRef, mobileToggleRef, wasMobileOpenRef, closeMobile);

  const headerElevated = scrolled || mobileMenuOpen;
  const headerCtaVisible = isDesktop || showContextualCta;

  return (
    <>
      <header
        className={`sticky top-0 z-40 h-14 border-b transition-colors duration-150 sm:h-16 ${
          headerElevated ? "border-border bg-surface" : "border-transparent bg-transparent"
        }`}
      >
        <div className="mx-auto flex h-full max-w-[1200px] items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
          <a
            href="#top"
            className="inline-flex min-h-[44px] items-center font-heading text-lg font-semibold tracking-tight text-primary no-underline"
          >
            Purvai
          </a>

          <div className="flex items-center justify-end gap-2 sm:gap-3">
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
          theme={theme}
          drawerRef={drawerRef}
          onThemeChange={onThemeChange}
          onOpenPurvai={onOpenPurvai}
          onClose={closeMobile}
        />
      )}
    </>
  );
}
