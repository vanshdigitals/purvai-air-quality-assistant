import { ArrowRight } from "lucide-react";
import type { RefObject } from "react";

interface LandingHeroProps {
  heroCtaRef: RefObject<HTMLButtonElement | null>;
  onOpenPurvai: () => void;
  onSeeHowItWorks: () => void;
}

export function HeroVerdictSpecimen() {
  return (
    <aside
      aria-label="Illustrative household verdict example"
      className="mx-auto mt-10 w-full max-w-[560px] text-left sm:mt-12"
    >
      <div className="relative overflow-hidden rounded-[10px] border border-border bg-surface shadow-[0_1px_3px_rgba(15,23,42,0.06)]">
        <div
          aria-hidden="true"
          className="absolute inset-y-0 left-0 w-1 bg-[var(--aqi-very-poor)]"
        />

        <div className="space-y-4 p-5 pl-6 sm:p-6 sm:pl-7">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-medium text-text-2">
            <span className="tabular-data">Illustrative · Noida · Modelled · 08:00 IST</span>
          </div>

          <div className="space-y-1.5">
            <div className="text-[11px] font-semibold tracking-[0.08em] text-muted uppercase">
              HOUSEHOLD VERDICT
            </div>
            <p className="font-heading text-xl leading-7 font-semibold text-text sm:text-2xl sm:leading-8">
              Stay indoors today. Run the purifier.
            </p>
          </div>

          <div className="flex flex-col gap-2 border-t border-border pt-3.5 text-sm sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
            <div className="inline-flex items-center gap-2 font-medium text-text">
              <span
                aria-hidden="true"
                className="h-2.5 w-2.5 shrink-0 rounded-full bg-[var(--aqi-very-poor)]"
              />
              <span className="tabular-data">Very Poor · AQI 318 · Illustrative</span>
            </div>
            <div className="text-xs font-medium text-text-2">
              GRAP Stage III in force · Illustrative
            </div>
          </div>
        </div>
      </div>

      <div className="mt-3 flex flex-col gap-1 px-1 text-xs text-muted sm:flex-row sm:items-center sm:justify-between">
        <span>Verdict from fixed rules.</span>
        <span>Every number shows its source and time.</span>
      </div>
    </aside>
  );
}

export function LandingHero({ heroCtaRef, onOpenPurvai, onSeeHowItWorks }: LandingHeroProps) {
  return (
    <section
      id="top"
      style={{ background: "var(--hero-gradient)" }}
      className="px-4 pt-12 pb-16 sm:px-6 sm:pt-16 sm:pb-24 lg:px-8 lg:pt-20 lg:pb-28"
    >
      <div className="mx-auto max-w-[720px] text-center">
        <p className="text-sm font-medium tracking-[0.01em] text-accent">
          Urban air quality assistant for Indian families
        </p>

        <h1 className="mt-4 font-heading text-[40px] leading-[1.1] font-semibold tracking-[-0.02em] text-text lg:text-[72px] lg:leading-[1.06] lg:tracking-[-0.025em]">
          Know the air. Act in time.
        </h1>

        <p className="mx-auto mt-5 max-w-[600px] text-[18px] leading-[28px] text-text-2 md:text-[20px] md:leading-[30px]">
          Purvai turns official air data into one clear plan for your household. Free, no sign-up,
          not medical advice.
        </p>

        <div className="mt-8 flex flex-col items-stretch justify-center gap-3 sm:flex-row sm:items-center">
          <button
            ref={heroCtaRef}
            type="button"
            onClick={onOpenPurvai}
            className="purvai-btn purvai-btn-primary px-6 text-base"
          >
            <span>Open Purvai</span>
            <ArrowRight size={18} aria-hidden />
          </button>

          <a
            href="#how-it-works"
            onClick={(event) => {
              event.preventDefault();
              onSeeHowItWorks();
            }}
            className="purvai-btn purvai-btn-secondary px-6 text-base"
          >
            See how it works
          </a>
        </div>
      </div>

      <HeroVerdictSpecimen />
    </section>
  );
}
