import React from "react";
import { describe, it, expect } from "vitest";
import { renderToString } from "react-dom/server";
import { RealisticWeatherAtmosphere, getMood } from "../src/components/weather/RealisticWeatherAtmosphere";
import { RealisticWeatherHero } from "../src/components/weather/RealisticWeatherHero";
import { WeatherTelemetryGrid } from "../src/components/weather/WeatherTelemetryGrid";
import { WeatherCard } from "../src/components/WeatherCard";
import type { ChatResponse } from "../src/types";

describe("Realistic Weather UI & GUI System", () => {
  describe("getMood & RealisticWeatherAtmosphere", () => {
    it("correctly identifies thunderstorm mood", () => {
      expect(getMood(95)).toBe("thunderstorm");
      expect(getMood(null, "Heavy thunderstorm ⛈")).toBe("thunderstorm");
      const html = renderToString(React.createElement(RealisticWeatherAtmosphere, { weathercode: 95 }));
      expect(html).toContain("weather-animate-lightning");
    });

    it("correctly identifies rain mood and renders rain streaks", () => {
      expect(getMood(61)).toBe("rain");
      expect(getMood(null, "पाऊस", 3.0)).toBe("rain");
      const html = renderToString(React.createElement(RealisticWeatherAtmosphere, { weathercode: 61, rainMm: 2.5 }));
      expect(html).toContain("weather-rain-streak");
      expect(html).toContain("weather-rain-ripple");
    });

    it("correctly identifies sunny mood and renders solar rays", () => {
      expect(getMood(0)).toBe("sunny");
      const html = renderToString(React.createElement(RealisticWeatherAtmosphere, { weathercode: 0 }));
      expect(html).toContain("solarRayGrad");
      expect(html).toContain("weather-animate-sun-breathe");
    });

    it("correctly identifies cloudy and fog moods", () => {
      expect(getMood(2)).toBe("cloudy");
      expect(getMood(45)).toBe("fog");
      const htmlCloudy = renderToString(React.createElement(RealisticWeatherAtmosphere, { weathercode: 2 }));
      expect(htmlCloudy).toContain("weather-animate-cloud-drift");
    });
  });

  describe("RealisticWeatherHero", () => {
    it("renders 3D sun orb for sunny conditions", () => {
      const html = renderToString(React.createElement(RealisticWeatherHero, { weathercode: 0, size: "lg" }));
      expect(html).toContain("sunSphereGrad");
      expect(html).toContain("weather-animate-sun-spin");
    });

    it("renders 3D cloud with sun for partly cloudy", () => {
      const html = renderToString(React.createElement(RealisticWeatherHero, { weathercode: 2 }));
      expect(html).toContain("cloudVolumetricGrad");
      expect(html).toContain("peekSunGrad");
    });

    it("renders animated raindrops for rain conditions", () => {
      const html = renderToString(React.createElement(RealisticWeatherHero, { weathercode: 61, rainMm: 4 }));
      expect(html).toContain("rainCloudGrad");
      expect(html).toContain("weather-drop-drip");
    });

    it("renders electric zigzag lightning for thunderstorm", () => {
      const html = renderToString(React.createElement(RealisticWeatherHero, { weathercode: 96 }));
      expect(html).toContain("stormCloudGrad");
      expect(html).toContain("polygon");
    });
  });

  describe("WeatherTelemetryGrid", () => {
    it("displays wind velocity and animated wind turbine", () => {
      const html = renderToString(
        React.createElement(WeatherTelemetryGrid, {
          currentTemp: 28,
          high: 30,
          low: 22,
          precipProb: 75,
          precipMm: 2.5,
          windKmh: 18,
          lang: "mr",
        })
      );
      expect(html).toContain("weather-animate-wind-spin");
      expect(html).toContain("18");
      expect(html).toContain("वाऱ्याचा वेग");
    });

    it("issues rain spray alert when precipitation risk is high", () => {
      const html = renderToString(
        React.createElement(WeatherTelemetryGrid, {
          currentTemp: 26,
          precipProb: 75,
          precipMm: 3.0,
          windKmh: 10,
          lang: "mr",
        })
      );
      expect(html).toContain("पाऊस अपेक्षित");
    });

    it("issues optimal spraying badge when conditions are clear", () => {
      const html = renderToString(
        React.createElement(WeatherTelemetryGrid, {
          currentTemp: 26,
          precipProb: 10,
          precipMm: 0,
          windKmh: 8,
          lang: "en",
        })
      );
      expect(html).toContain("Optimal");
    });
  });

  describe("WeatherCard Component Integration", () => {
    const mockChatResponse: ChatResponse = {
      language: "mr",
      kind: "weather",
      status: "ready",
      answer: "पुणे — हवामान अंदाज",
      premium: {
        type: "weather_weekly",
        meta: {
          city: "पुणे",
          region: "Maharashtra",
          current_temp: 25,
          current_condition: "Cloudy ⛅",
          weathercode: 2,
          high: 30,
          low: 22,
          precip_prob_today: 71,
          precip_today_mm: 1.5,
          wind_kmh: 14,
          total_rain_mm: 11.4,
          forecast: {
            city: "पुणे",
            region: "Maharashtra",
            current_temp: 25,
            current_condition: "Cloudy ⛅",
            weathercode: 2,
            high: 30,
            low: 22,
            precip_prob_today: 71,
            precip_today_mm: 1.5,
            wind_kmh: 14,
            total_rain_mm: 11.4,
            days: [
              { date: "2026-09-11", min_temp: 22, max_temp: 30, precipitation: 1.5, precip_prob: 71, weathercode: 51 },
              { date: "2026-09-12", min_temp: 21, max_temp: 30, precipitation: 4.0, precip_prob: 86, weathercode: 63 },
              { date: "2026-09-13", min_temp: 23, max_temp: 26, precipitation: 0.7, precip_prob: 88, weathercode: 51 },
              { date: "2026-09-14", min_temp: 23, max_temp: 28, precipitation: 1.3, precip_prob: 84, weathercode: 51 },
              { date: "2026-09-15", min_temp: 22, max_temp: 29, precipitation: 0.3, precip_prob: 75, weathercode: 80 },
              { date: "2026-09-16", min_temp: 22, max_temp: 30, precipitation: 3.0, precip_prob: 85, weathercode: 63 },
              { date: "2026-09-17", min_temp: 22, max_temp: 30, precipitation: 0.6, precip_prob: 90, weathercode: 80 },
            ],
          },
        },
      },
    };

    it("renders WeatherCard with 3D hero, telemetry grid, atmosphere, and 7-day strip", () => {
      const html = renderToString(React.createElement(WeatherCard, { data: mockChatResponse }));
      expect(html).toContain("पुणे");
      expect(html).toContain("25");
      expect(html).toContain("weatherHighArea");
      expect(html).toContain("weather-animate-wind-spin");
      expect(html).toContain("71%");
    });
  });
});
