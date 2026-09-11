import React from "react";
import { describe, it, expect } from "vitest";
import { renderToString } from "react-dom/server";
import { WeatherChart, type ForecastDay } from "../src/components/WeatherChart";

describe("WeatherChart Component", () => {
  const sampleDays: ForecastDay[] = [
    { date: "2026-09-11", min_temp: 21.5, max_temp: 29.9, precipitation: 1.5, precip_prob: 71, weathercode: 51 },
    { date: "2026-09-12", min_temp: 20.8, max_temp: 29.7, precipitation: 4.0, precip_prob: 86, weathercode: 63 },
    { date: "2026-09-13", min_temp: 22.8, max_temp: 26.2, precipitation: 0.7, precip_prob: 88, weathercode: 51 },
    { date: "2026-09-14", min_temp: 22.5, max_temp: 28.1, precipitation: 1.3, precip_prob: 84, weathercode: 51 },
    { date: "2026-09-15", min_temp: 22.4, max_temp: 29.3, precipitation: 0.3, precip_prob: 75, weathercode: 80 },
    { date: "2026-09-16", min_temp: 22.1, max_temp: 29.8, precipitation: 3.0, precip_prob: 85, weathercode: 63 },
    { date: "2026-09-17", min_temp: 21.5, max_temp: 29.6, precipitation: 0.6, precip_prob: 90, weathercode: 80 },
  ];

  it("returns empty markup if days array has fewer than 2 days", () => {
    const htmlEmpty = renderToString(React.createElement(WeatherChart, { days: [] }));
    expect(htmlEmpty).toBe("");
    const htmlSingle = renderToString(React.createElement(WeatherChart, { days: [sampleDays[0]] }));
    expect(htmlSingle).toBe("");
  });

  it("renders with sample 7-day forecast data", () => {
    const html = renderToString(React.createElement(WeatherChart, { days: sampleDays, lang: "mr", totalRain: 11.4 }));
    expect(html).toContain("svg");
    expect(html).toContain("11.4");
    expect(html).toContain("साप्ताहिक हवामान आलेख");
    expect(html).toContain("weatherHighArea");
  });

  it("supports multilingual prop without crashing", () => {
    const resHi = renderToString(React.createElement(WeatherChart, { days: sampleDays, lang: "hi" }));
    const resEn = renderToString(React.createElement(WeatherChart, { days: sampleDays, lang: "en" }));
    expect(resHi).toContain("svg");
    expect(resEn).toContain("svg");
  });
});
