import React from "react";
import { describe, it, expect } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { resolveResponseLanguage, safeWebUrl } from "./responseLanguage";
import { SearchImageGallery } from "../components/SearchImageGallery";
import { DEFAULT_SETTINGS } from "./settings";

describe("language and image references", () => {
  it("retains Hindi for a district reply and allows an explicit language change", () => {
    expect(resolveResponseLanguage("सोलापुर", "auto", "hi", true)).toBe("hi");
    expect(resolveResponseLanguage("Solapur", "auto", "hi", true)).toBe("hi");
    expect(resolveResponseLanguage("सोलापुर", "auto", "hi")).toBe("hi");
    expect(resolveResponseLanguage("और कल?", "auto", "hi")).toBe("hi");
    expect(resolveResponseLanguage("सोलापुर", "en", "hi", true)).toBe("en");
    expect(resolveResponseLanguage("पिकासाठी काय करावे", "auto", "hi")).toBe("mr");
  });
  it("uses auto for new installs and honors explicit selections", () => {
    expect(DEFAULT_SETTINGS.language).toBe("auto");
    expect(resolveResponseLanguage("काय करावे", "en")).toBe("en");
    expect(resolveResponseLanguage("supply chain and wheat spike", "auto")).toBe("en");
    expect(resolveResponseLanguage("फसल में क्या करें", "auto")).toBe("hi");
  });
  it("renders image assets with separate source page links", () => {
    const html = renderToStaticMarkup(<SearchImageGallery language="en" images={[{title:"Cotton",image_url:"https://images.example/crop.jpg",url:"https://example.org/page"}]} />);
    expect(html).toContain('src="https://images.example/crop.jpg"');
    expect(html).toContain('href="https://example.org/page"');
    expect(html).toContain("do not establish a crop diagnosis");
  });
  it("rejects unsafe links", () => {
    expect(safeWebUrl("javascript:alert(1)")).toBeUndefined();
    expect(safeWebUrl("https://user:pass@example.org")).toBeUndefined();
    expect(renderToStaticMarkup(<SearchImageGallery language="en" images={[{image_url:"javascript:bad",url:"https://example.org"}]} />)).toBe("");
  });
});
