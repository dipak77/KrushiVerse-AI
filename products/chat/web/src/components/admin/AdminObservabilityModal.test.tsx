import React from "react";
import { describe, it, expect } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { AdminObservabilityModal } from "./AdminObservabilityModal";

const adminUser = { uid: "u1", displayName: "Admin", email: "haranedipak@gmail.com" } as any;

// useEffect (data fetch) does not run under renderToStaticMarkup, so the
// modal renders its no-data states — which must never contain fabricated
// statistics.
describe("AdminObservabilityModal shows real data or honest empty states", () => {
  it("renders no fabricated QA numbers before data loads", () => {
    const html = renderToStaticMarkup(
      <AdminObservabilityModal open={true} onClose={() => {}} user={adminUser} />
    );
    for (const invented of ["71,599", "71.5k", "57,734", "22,355", "22,041", "27,203", "24,420"]) {
      expect(html).not.toContain(invented);
    }
  });

  it("renders no fabricated feedback rows before data loads", () => {
    const html = renderToStaticMarkup(
      <AdminObservabilityModal open={true} onClose={() => {}} user={adminUser} />
    );
    expect(html).not.toContain("a898efa3911a");
    expect(html).not.toContain("c90596986ab1");
  });

  it("shows an honest empty telemetry state", () => {
    const html = renderToStaticMarkup(
      <AdminObservabilityModal open={true} onClose={() => {}} user={adminUser} />
    );
    expect(html).toContain("No requests recorded yet");
  });

  it("denies non-admin users without leaking data", () => {
    const html = renderToStaticMarkup(
      <AdminObservabilityModal
        open={true}
        onClose={() => {}}
        user={{ uid: "u2", email: "someone@example.org" } as any}
      />
    );
    expect(html).toContain("Admin Only");
    expect(html).not.toContain("Live Requests");
  });
});
