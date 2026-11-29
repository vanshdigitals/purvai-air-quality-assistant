import { Check, Menu, Monitor, Moon, Sun, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { ThemeControl } from "../../components/ThemeControl";
import type { ThemeChoice } from "../../lib/theme";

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

export function LandingHeader({
  activeSection,
  showContextualCta,
  onOpenPurvai,
  onNavigateSection,
  theme,
  onThemeChange,
}: LandingHeaderProps) {
  const [scrolled, setScrolled] = useState(false);
  const [themeMenuOpen, setThemeMenuOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isDesktop, setIsDesktop] = useState(() =>
    typeof window !== "undefined" && typeof window.matchMedia === "function"
      ? window.matchMedia("(min-width: 1024px)").matches
      : false
  );

  const themeMenuRef = useRef<HTMLDivElement>(null);
  const themeTriggerRef = useRef<HTMLButtonElement>(null);
  const mobileToggleRef = useRef<HTMLButtonElement>(null);
  const firstMobileLinkRef = useRef<HTMLAnchorElement>(null);
  const wasMobileOpenRef = useRef(false);

  useEffect(() => {
    const updateScroll = () => {
      setScrolled(window.scrollY > 8);
    };
    updateScroll();
    window.addEventListener("scroll", updateScroll, { passive: true });
    return () => window.removeEventListener("scroll", updateScroll);
  }, []);

  // Close desktop Appearance menu on outside click or Escape
  useEffect(() => {
    if (!themeMenuOpen) return;
    const handlePointerDown = (event: MouseEvent) => {
      if (themeMenuRef.current && !themeMenuRef.current.contains(event.target as Node)) {
        setThemeMenuOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setThemeMenuOpen(false);
        themeTriggerRef.current?.focus();
      }
    };
    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [themeMenuOpen]);

  // Mobile drawer: body scroll lock, Escape handling, focus management
  useEffect(() => {
    if (mobileMenuOpen) {
      wasMobileOpenRef.current = true;
      const previousOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";
      const raf = window.requestAnimationFrame(() => {
        firstMobileLinkRef.current?.focus();
      });
      const handleKeyDown = (event: KeyboardEvent) => {
        if (event.key === "Escape") {
          setMobileMenuOpen(false);
        }
      };
      document.addEventListener("keydown", handleKeyDown);
      return () => {
        window.cancelAnimationFrame(raf);
        document.body.style.overflow = previousOverflow;
        document.removeEventListener("keydown", handleKeyDown);
      };
    }

    if (wasMobileOpenRef.current) {
      wasMobileOpenRef.current = false;
      mobileToggleRef.current?.focus();
    }
  }, [mobileMenuOpen]);

  // Close mobile drawer if viewport widens to desktop & track isDesktop
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia("(min-width: 1024px)");
    const onChange = (event: MediaQueryListEvent) => {
      setIsDesktop(event.matches);
      if (event.matches) {
        setMobileMenuOpen(false);
      }
    };
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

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
          {/* LEFT: Purvai text wordmark */}
          <div className="flex items-center justify-self-start">
            <a
              href="#top"
              className="inline-flex min-h-[44px] items-center font-heading text-lg font-semibold tracking-tight text-primary no-underline"
            >
              Purvai
            </a>
          </div>

          {/* CENTRE: Desktop navigation (genuinely centred in 1fr auto 1fr grid) */}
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

          {/* RIGHT: Desktop actions + Tablet/Mobile contextual CTA & menu button */}
          <div className="flex items-center justify-end gap-2 sm:gap-3 justify-self-end">
            {/* Desktop compact theme icon + Appearance menu */}
            <div ref={themeMenuRef} className="relative hidden lg:block">
              <button
                ref={themeTriggerRef}
                type="button"
                aria-label="Appearance"
                aria-haspopup="menu"
                aria-expanded={themeMenuOpen}
                onClick={() => setThemeMenuOpen((prev) => !prev)}
                className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-[6px] border border-transparent text-text-2 transition-colors duration-150 hover:bg-subtle hover:text-text"
              >
                <ThemeIcon theme={theme} />
              </button>

              {themeMenuOpen && (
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
                          setThemeMenuOpen(false);
                          themeTriggerRef.current?.focus();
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

            {/* Contextual Open Purvai CTA:
                - Desktop (>= 1024px): always visible.
                - Tablet/Mobile (< 1024px): reserved slot, 150ms opacity transition when hero CTA scrolls out of view. */}
            <div className="inline-flex items-center">
              <button
                type="button"
                onClick={onOpenPurvai}
                aria-hidden={!headerCtaVisible ? true : undefined}
                tabIndex={headerCtaVisible ? 0 : -1}
                className={`purvai-btn purvai-btn-primary whitespace-nowrap px-3.5 text-sm transition-opacity duration-150 sm:px-4 ${
                  headerCtaVisible ? "opacity-100" : "pointer-events-none opacity-0"
                }`}
              >
                Open Purvai
              </button>
            </div>

            {/* Tablet & Mobile menu toggle (< 1024px) */}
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

      {/* Full-height mobile & tablet navigation drawer (< 1024px) */}
      {mobileMenuOpen && (
        <div
          id="landing-mobile-menu"
          role="dialog"
          aria-modal="true"
          aria-label="Site navigation"
          className="fixed inset-x-0 top-14 bottom-0 z-30 flex flex-col overflow-y-auto bg-surface px-4 pt-6 pb-[max(1.25rem,env(safe-area-inset-bottom))] sm:top-16 sm:px-6 lg:hidden"
        >
          <nav aria-label="Mobile navigation" className="flex flex-col gap-1">
            {LANDING_NAV_ITEMS.map((item, idx) => {
              const isActive = activeSection === item.id;
              return (
                <a
                  key={item.id}
                  ref={idx === 0 ? firstMobileLinkRef : undefined}
                  href={item.href}
                  onClick={() => {
                    onNavigateSection(item.id);
                    setMobileMenuOpen(false);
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
                setMobileMenuOpen(false);
                onOpenPurvai();
              }}
              className="purvai-btn purvai-btn-primary w-full"
            >
              Open Purvai
            </button>
          </div>
        </div>
      )}
    </>
  );
}
