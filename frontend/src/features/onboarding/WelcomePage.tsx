import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState, type RefObject } from "react";
import { useNavigate } from "react-router";

import { fetchHousehold } from "../../lib/api";
import {
  applyThemeToDocument,
  getStoredTheme,
  setThemePreference,
  type ThemeChoice,
} from "../../lib/theme";
import { LANDING_NAV_ITEMS, LandingHeader } from "../landing/LandingHeader";
import { LandingHero } from "../landing/LandingHero";

function useLandingObservers(heroCtaRef: RefObject<HTMLButtonElement | null>) {
  const [showContextualCta, setShowContextualCta] = useState(false);
  const [activeSection, setActiveSection] = useState<string>("how-it-works");

  // M2 Contextual CTA: hide header CTA while hero CTA is visible (< 1024px), reveal when scrolled out
  useEffect(() => {
    const target = heroCtaRef.current;
    if (!target || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[0];
        if (entry) setShowContextualCta(!entry.isIntersecting);
      },
      { rootMargin: "-56px 0px 0px 0px", threshold: 0 }
    );
    observer.observe(target);
    return () => observer.disconnect();
  }, [heroCtaRef]);

  // Track active section anchor via IntersectionObserver
  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    const elements = LANDING_NAV_ITEMS.map((item) => document.getElementById(item.id)).filter(
      (el): el is HTMLElement => el !== null
    );
    if (elements.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries.find((entry) => entry.isIntersecting);
        if (visible?.target.id) setActiveSection(visible.target.id);
      },
      { rootMargin: "-30% 0px -60% 0px" }
    );
    for (const el of elements) observer.observe(el);
    return () => observer.disconnect();
  }, []);

  return { showContextualCta, activeSection, setActiveSection };
}

function LandingFooter() {
  return (
    <footer className="border-t border-border bg-surface px-4 py-6 sm:px-6 lg:px-8">
      <div className="mx-auto flex max-w-[1200px] flex-wrap items-center justify-between gap-4 text-sm text-text-2">
        <span>Purvai · Know the air. Act in time.</span>
        <a
          href="https://github.com/vanshdigitals/purvai-air-quality-assistant"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex min-h-[44px] items-center font-medium text-primary underline-offset-4 hover:underline"
        >
          GitHub
        </a>
      </div>
    </footer>
  );
}

export default function WelcomePage() {
  const navigate = useNavigate();
  const heroCtaRef = useRef<HTMLButtonElement>(null);
  const [theme, setTheme] = useState<ThemeChoice>(() => getStoredTheme());
  const { showContextualCta, activeSection, setActiveSection } = useLandingObservers(heroCtaRef);

  const householdQuery = useQuery({
    queryKey: ["household"],
    queryFn: fetchHousehold,
    retry: false,
  });

  useEffect(() => {
    if (theme !== "system" || typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => applyThemeToDocument("system");
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [theme]);

  const handleOpenPurvai = () => {
    void navigate(householdQuery.data?.id ? "/today" : "/welcome/location");
  };

  const handleNavigateSection = (id: string) => {
    setActiveSection(id);
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="flex min-h-screen flex-col bg-bg text-text">
      <a href="#main-content" className="purvai-skip-link">
        Skip to main content
      </a>

      <LandingHeader
        activeSection={activeSection}
        showContextualCta={showContextualCta}
        onOpenPurvai={handleOpenPurvai}
        onNavigateSection={handleNavigateSection}
        theme={theme}
        onThemeChange={(choice) => {
          setTheme(choice);
          setThemePreference(choice);
        }}
      />

      <main id="main-content" tabIndex={-1} className="flex-1">
        <LandingHero
          heroCtaRef={heroCtaRef}
          onOpenPurvai={handleOpenPurvai}
          onSeeHowItWorks={() => handleNavigateSection("how-it-works")}
        />
        <div aria-hidden="true">
          <div id="how-it-works" className="scroll-mt-20" />
          <div id="your-day" className="scroll-mt-20" />
          <div id="ai-safety" className="scroll-mt-20" />
          <div id="data-and-privacy" className="scroll-mt-20" />
        </div>
      </main>

      <LandingFooter />
    </div>
  );
}
