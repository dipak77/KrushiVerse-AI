/** Client location helpers for live weather */

const LOC_KEY = "krushi_user_location_v1";
const CITY_KEY = "krushi_profile_city_v1";

export type StoredLocation = {
  lat: number;
  lon: number;
  accuracy?: number;
  updatedAt: number;
  source: "gps" | "manual";
};

export function getProfileCity(): string {
  try {
    return (localStorage.getItem(CITY_KEY) || "").trim();
  } catch {
    return "";
  }
}

export function setProfileCity(city: string) {
  try {
    localStorage.setItem(CITY_KEY, city.trim());
  } catch {
    /* ignore */
  }
}

export function getStoredLocation(): StoredLocation | null {
  try {
    const raw = localStorage.getItem(LOC_KEY);
    if (!raw) return null;
    const j = JSON.parse(raw) as StoredLocation;
    if (typeof j.lat === "number" && typeof j.lon === "number") return j;
  } catch {
    /* ignore */
  }
  return null;
}

export function saveLocation(loc: StoredLocation) {
  try {
    localStorage.setItem(LOC_KEY, JSON.stringify(loc));
  } catch {
    /* ignore */
  }
}

/** Request browser GPS once (or use cache < 6h). Never throws. */
export async function ensureUserLocation(timeoutMs = 6000): Promise<StoredLocation | null> {
  const cached = getStoredLocation();
  if (cached && Date.now() - cached.updatedAt < 6 * 60 * 60 * 1000) {
    return cached;
  }
  if (typeof navigator === "undefined" || !navigator.geolocation) {
    return cached;
  }
  return new Promise((resolve) => {
    const timer = window.setTimeout(() => resolve(cached), timeoutMs);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        window.clearTimeout(timer);
        const next: StoredLocation = {
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
          updatedAt: Date.now(),
          source: "gps",
        };
        saveLocation(next);
        resolve(next);
      },
      () => {
        window.clearTimeout(timer);
        resolve(cached);
      },
      { enableHighAccuracy: false, timeout: timeoutMs, maximumAge: 30 * 60 * 1000 }
    );
  });
}
