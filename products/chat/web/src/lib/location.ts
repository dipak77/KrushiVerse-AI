
const LOC_KEY = "krushi_user_location_v1";
const CITY_KEY = "krushi_profile_city_v1";

export type StoredLocation = {
  lat: number;
  lon: number;
  accuracy?: number;
  updatedAt: number;
  source: "gps" | "manual" | "ip";
};

export function getProfileCity(): string {
  try { return (localStorage.getItem(CITY_KEY) || "").trim().slice(0, 64); } catch { return ""; }
}

export function setProfileCity(city: string) {
  try { localStorage.setItem(CITY_KEY, city.trim().slice(0, 64)); } catch {}
}

export function getStoredLocation(): StoredLocation | null {
  try {
    const raw = localStorage.getItem(LOC_KEY);
    if (!raw) return null;
    const j = JSON.parse(raw) as StoredLocation;
    if (typeof j.lat === "number" && typeof j.lon === "number" && Math.abs(j.lat) <= 90 && Math.abs(j.lon) <= 180) return j;
  } catch {}
  return null;
}

export function saveLocation(loc: StoredLocation) {
  try { localStorage.setItem(LOC_KEY, JSON.stringify({ ...loc, updatedAt: Date.now() })); } catch {}
}

export function clearLocation() {
  try { localStorage.removeItem(LOC_KEY); localStorage.removeItem(CITY_KEY); } catch {}
}

export async function ensureUserLocation(timeoutMs = 6000): Promise<StoredLocation | null> {
  const cached = getStoredLocation();
  // Cache valid 6h
  if (cached && Date.now() - cached.updatedAt < 6 * 60 * 60 * 1000) return cached;
  if (typeof navigator === "undefined" || !navigator.geolocation) return cached;

  return new Promise((resolve) => {
    const timer = window.setTimeout(() => resolve(cached), timeoutMs);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        window.clearTimeout(timer);
        // Reject low accuracy > 5km
        if (pos.coords.accuracy > 5000) { resolve(cached); return; }
        const next: StoredLocation = {
          lat: Number(pos.coords.latitude.toFixed(6)),
          lon: Number(pos.coords.longitude.toFixed(6)),
          accuracy: Math.round(pos.coords.accuracy),
          updatedAt: Date.now(),
          source: "gps",
        };
        saveLocation(next);
        resolve(next);
      },
      () => { window.clearTimeout(timer); resolve(cached); },
      { enableHighAccuracy: false, timeout: timeoutMs, maximumAge: 30 * 60 * 1000 }
    );
  });
}

export function formatLocation(loc: StoredLocation | null): string {
  if (!loc) return "";
  return `${loc.lat.toFixed(4)}, ${loc.lon.toFixed(4)}${loc.accuracy ? ` ±${loc.accuracy}m` : ""}`;
}
