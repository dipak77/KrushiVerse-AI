import React from "react";
import { describe, it, expect } from "vitest";
import { renderToString } from "react-dom/server";
import { detectWeatherState, getLocalizedCondition } from "../src/components/weather/weatherStateDetector";
import { RealisticWeatherAtmosphere } from "../src/components/weather/RealisticWeatherAtmosphere";
import { RealisticWeatherHero } from "../src/components/weather/RealisticWeatherHero";
import { WeatherTelemetryGrid } from "../src/components/weather/WeatherTelemetryGrid";
import { WeatherCard } from "../src/components/WeatherCard";
import type { ChatResponse } from "../src/types";

describe("Realistic Weather Prediction & State Detection System", () => {
  describe("detectWeatherState", () => {
    it("identifies thunderstorm on code >= 95 or keyword", () => {
      expect(detectWeatherState({ code: 95 })).toBe("thunderstorm");
      expect(detectWeatherState({ condition: "Heavy storm ⛈" })).toBe("thunderstorm");
    });

    it("identifies heavy rain on high precipitation volume", () => {
      expect(detectWeatherState({ rainMm: 6.0 })).toBe("heavy_rain");
      expect(detectWeatherState({ code: 65 })).toBe("heavy_rain");
    });

    it("identifies mix of sun and passing rain (ऊन-पाऊस / धूप-छांव)", () => {
      expect(detectWeatherState({ code: 2, rainMm: 0.8, precipProb: 45 })).toBe("mix_sun_rain");
      expect(detectWeatherState({ condition: "ऊन-पाऊस" })).toBe("mix_sun_rain");
    });

    it("identifies rain and showers when precipitation probability is high", () => {
      expect(detectWeatherState({ code: 2, rainMm: 1.5, precipProb: 71 })).toBe("rain");
      expect(detectWeatherState({ code: 61 })).toBe("rain");
    });

    it("identifies overcast when dense clouds with zero rain", () => {
      expect(detectWeatherState({ code: 3, rainMm: 0, precipProb: 10 })).toBe("overcast");
    });

    it("identifies partly cloudy when sun with soft clouds and no rain", () => {
      expect(detectWeatherState({ code: 2, rainMm: 0, precipProb: 15 })).toBe("partly_cloudy");
    });

    it("identifies sunny and clear sky", () => {
      expect(detectWeatherState({ code: 0, rainMm: 0, precipProb: 5 })).toBe("sunny");
    });

    it("identifies fog and mist", () => {
      expect(detectWeatherState({ code: 45 })).toBe("fog");
    });

    it("identifies windy when high air velocity", () => {
      expect(detectWeatherState({ code: 1, windKmh: 28, rainMm: 0 })).toBe("windy");
    });
  });

  describe("getLocalizedCondition", () => {
    it("localizes conditions across Marathi, Hindi, and English", () => {
      expect(getLocalizedCondition("mix_sun_rain", "mr", 50)).toContain("ऊन-पाऊस");
      expect(getLocalizedCondition("mix_sun_rain", "hi", 50)).toContain("धूप-छांव");
      expect(getLocalizedCondition("mix_sun_rain", "en", 50)).toContain("Sun & Showers");

      expect(getLocalizedCondition("rain", "mr", 71)).toContain("पाऊस");
      expect(getLocalizedCondition("rain", "hi", 71)).toContain("वर्षा");
      expect(getLocalizedCondition("rain", "en", 71)).toContain("Rain & Showers");

      expect(getLocalizedCondition("sunny", "mr")).toContain("निरभ्र");
      expect(getLocalizedCondition("sunny", "en")).toContain("Sunny");
    });
  });

  describe("RealisticWeatherHero Component for All States", () => {
    it("renders mix of sun and rain with glistening raindrops", () => {
      const html = renderToString(
        React.createElement(RealisticWeatherHero, { code: 2, rainMm: 0.8, precipProb: 45 })
      );
      expect(html).toContain("mixSunGrad");
      expect(html).toContain("weather-drop-drip");
    });

    it("renders heavy rain with multiple stream droplets", () => {
      const html = renderToString(React.createElement(RealisticWeatherHero, { code: 65, rainMm: 7 }));
      expect(html).toContain("heavyRainGrad");
      expect(html).toContain("weather-drop-drip");
    });

    it("renders overcast dual-layer clouds", () => {
      const html = renderToString(React.createElement(RealisticWeatherHero, { code: 3 }));
      expect(html).toContain("overcastGrad");
    });

    it("renders sunny radiant orb", () => {
      const html = renderToString(React.createElement(RealisticWeatherHero, { code: 0 }));
      expect(html).toContain("sunSphereGrad");
      expect(html).toContain("weather-animate-sun-spin");
    });

    it("renders thunderstorm with electric lightning", () => {
      const html = renderToString(React.createElement(RealisticWeatherHero, { code: 95 }));
      expect(html).toContain("stormCloudGrad");
      expect(html).toContain("polygon");
    });
  });

  describe("RealisticWeatherAtmosphere Component", () => {
    it("renders mix atmosphere with sunbeam and light rain", () => {
      const html = renderToString(
        React.createElement(RealisticWeatherAtmosphere, { code: 2, rainMm: 0.8, precipProb: 45 })
      );
      expect(html).toContain("weather-rain-streak");
    });

    it("renders solar rays on sunny conditions", () => {
      const html = renderToString(React.createElement(RealisticWeatherAtmosphere, { code: 0 }));
      expect(html).toContain("atmSolarRay");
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

    it("truthfully detects rain condition and renders rain effect instead of plain dry cloudy", () => {
      const html = renderToString(React.createElement(WeatherCard, { data: mockChatResponse }));
      expect(html).toContain("पुणे");
      expect(html).toContain("25");
      // Must reflect rain / showers, NOT plain dry "Cloudy"
      expect(html).toContain("पाऊस");
      expect(html).toContain("71%");
      expect(html).toContain("weatherHighArea");
      expect(html).toContain("weather-animate-wind-spin");
    });

    it("truthfully detects calm dry current moment (0mm rain, 10% prob) without rain streaks", () => {
      const dryRealResponse: ChatResponse = {
        language: "en",
        kind: "weather",
        status: "ready",
        answer: "Pune — Weather Forecast",
        premium: {
          type: "weather_weekly",
          meta: {
            city: "Pune",
            region: "Maharashtra",
            current_temp: 25,
            current_condition: "Cloudy",
            weathercode: 0,
            high: 30,
            low: 22,
            precip_prob_today: 10,
            precip_today_mm: 0,
            wind_kmh: 11,
            forecast: {
              city: "Pune",
              region: "Maharashtra",
              current_temp: 25,
              current_condition: "Cloudy",
              weathercode: 0,
              high: 30,
              low: 22,
              precip_prob_today: 10,
              precip_today_mm: 0,
              wind_kmh: 11,
              humidity: 79,
              hours: [
                { time: "2026-09-11T20:00", temp: 25, precip_prob: 10, precip_mm: 0, weathercode: 0 },
                { time: "2026-09-11T21:00", temp: 24, precip_prob: 10, precip_mm: 0, weathercode: 1 },
              ],
              days: [
                { date: "2026-09-11", min_temp: 22, max_temp: 30, precipitation: 1.5, precip_prob: 71, weathercode: 53 },
                { date: "2026-09-12", min_temp: 21, max_temp: 29, precipitation: 4.0, precip_prob: 86, weathercode: 55 },
              ],
            },
          },
        },
      };

      const html = renderToString(React.createElement(WeatherCard, { data: dryRealResponse }));
      expect(html).toContain("Pune");
      expect(html).toContain("25");
      expect(html).toContain("Cloudy");
      expect(html).toMatch(/79<!-- -->%|79%/);
      expect(html).toContain("Hourly Forecast");
      // Must NOT render active rain streaks when it is dry right now!
      expect(html).not.toContain("weather-rain-streak");
    });
  });
});
