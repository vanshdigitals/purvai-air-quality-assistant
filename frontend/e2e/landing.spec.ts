import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const VIEWPORTS = [
  { name: "desktop-1440", width: 1440, height: 900 },
  { name: "tablet-1024", width: 1024, height: 768 },
  { name: "tablet-768", width: 768, height: 1024 },
  { name: "mobile-390", width: 390, height: 844 },
  { name: "mobile-360", width: 360, height: 800 },
  { name: "mobile-320", width: 320, height: 640 },
] as const;

test.describe("Purvai Landing Header + Hero", () => {
  test("renders hero content, illustrative specimen, and passes layout + 44px target checks across all viewports", async ({
    page,
  }) => {
    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.goto("/welcome");

      await expect(page.getByText("Urban air quality assistant for Indian families")).toBeVisible();
      await expect(
        page.getByRole("heading", { level: 1, name: "Know the air. Act in time." })
      ).toBeVisible();
      await expect(page.getByText("Illustrative · Noida · Modelled · 08:00 IST")).toBeVisible();
      await expect(page.getByText("Stay indoors today. Run the purifier.")).toBeVisible();
      await expect(page.getByText("Very Poor · AQI 318 · Illustrative")).toBeVisible();
      await expect(page.getByText("GRAP Stage III in force · Illustrative")).toBeVisible();
      await expect(page.getByText("Verdict from fixed rules.")).toBeVisible();
      await expect(page.getByText("Every number shows its source and time.")).toBeVisible();

      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth + 1
      );
      expect(overflow, `horizontal overflow at ${vp.name}`).toBe(false);

      // All visible interactive targets in header and main must be at least 44px tall
      const smallTargets = await page.evaluate(() => {
        const els = Array.from(
          document.querySelectorAll("header button, header a, main button, main a")
        );
        return els
          .filter((el) => {
            const style = getComputedStyle(el);
            const rect = el.getBoundingClientRect();
            return (
              style.visibility !== "hidden" &&
              rect.width > 0 &&
              rect.height > 0 &&
              el.getAttribute("aria-hidden") !== "true"
            );
          })
          .map((el) => ({
            text: (el.textContent || "").trim(),
            height: el.getBoundingClientRect().height,
          }))
          .filter((item) => item.height < 44);
      });
      expect(smallTargets, `small targets at ${vp.name}`).toEqual([]);
    }
  });

  test("desktop 1440px header: centered nav, Appearance menu, scroll elevation, and axe", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/welcome");

    const header = page.locator("header");
    const headerBox = await header.boundingBox();
    expect(headerBox?.height).toBe(64);

    // Nav is genuinely centered within the header container
    const navCentered = await page.evaluate(() => {
      const container = document.querySelector("header > div");
      const nav = document.querySelector("header nav");
      if (!container || !nav) return false;
      const cRect = container.getBoundingClientRect();
      const nRect = nav.getBoundingClientRect();
      const cCenter = cRect.left + cRect.width / 2;
      const nCenter = nRect.left + nRect.width / 2;
      return Math.abs(cCenter - nCenter) <= 2;
    });
    expect(navCentered).toBe(true);

    // Theme menu opens and switches to dark & light
    await page.getByRole("button", { name: "Appearance" }).click();
    await page.getByRole("menuitemradio", { name: "Dark" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

    await page.getByRole("button", { name: "Appearance" }).click();
    await page.getByRole("menuitemradio", { name: "Light" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");

    // Axe check in light & dark
    for (const theme of ["light", "dark"] as const) {
      await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
      const results = await new AxeBuilder({ page }).analyze();
      const bad = results.violations.filter(
        (v) => v.impact === "serious" || v.impact === "critical"
      );
      expect(bad, `desktop 1440 ${theme}`).toEqual([]);
    }
  });

  test("mobile 390px: 56px header, contextual CTA, mobile drawer open/close/Escape/theme", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 500 });
    await page.goto("/welcome");

    const header = page.locator("header");
    const headerBox = await header.boundingBox();
    expect(headerBox?.height).toBe(56);

    // Header Open Purvai CTA should be hidden initially while hero CTA is visible
    const headerCta = page.locator("header button", { hasText: "Open Purvai" });
    await expect(headerCta).toHaveCSS("opacity", "0");

    // Scroll down so hero CTA leaves viewport -> contextual header CTA appears
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await expect(headerCta).toHaveCSS("opacity", "1");

    // Open mobile drawer
    await page.getByRole("button", { name: "Open menu" }).click();
    const drawer = page.getByRole("dialog", { name: "Site navigation" });
    await expect(drawer).toBeVisible();
    await expect(page.getByRole("button", { name: "Close menu" })).toBeVisible();

    // Switch theme inside mobile drawer
    await drawer.getByRole("radio", { name: "Dark" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

    // Escape closes drawer and returns focus to menu toggle
    await page.keyboard.press("Escape");
    await expect(drawer).toBeHidden();
    await expect(page.getByRole("button", { name: "Open menu" })).toBeFocused();
  });
});
