import { describe, it, expect } from "vitest";

describe("Admin Observability Authorization & Constraints", () => {
  const checkAdmin = (email?: string | null) => {
    return email?.toLowerCase().trim() === "haranedipak@gmail.com";
  };

  it("authorizes haranedipak@gmail.com exclusively", () => {
    expect(checkAdmin("haranedipak@gmail.com")).toBe(true);
    expect(checkAdmin("  Haranedipak@gmail.com ")).toBe(true);
    expect(checkAdmin("HARANEDIPAK@GMAIL.COM")).toBe(true);
  });

  it("denies access to non-admin emails and guests", () => {
    expect(checkAdmin(null)).toBe(false);
    expect(checkAdmin(undefined)).toBe(false);
    expect(checkAdmin("")).toBe(false);
    expect(checkAdmin("farmer@gmail.com")).toBe(false);
    expect(checkAdmin("admin@aikrushimitra.in")).toBe(false);
    expect(checkAdmin("haranedipak@yahoo.com")).toBe(false);
  });
});
