import { useState, useEffect } from "react";

export type KrushiSection = "overview" | "chat" | "factory" | "eval" | "weather";

interface KrushiState {
  currentSection: KrushiSection;
  setSection: (section: KrushiSection) => void;
}

type Listener = () => void;

let globalSection: KrushiSection = "overview";
const listeners = new Set<Listener>();

export function setKrushiSection(section: KrushiSection) {
  globalSection = section;
  listeners.forEach((l) => l());
}

export function useKrushi<T>(selector: (state: KrushiState) => T): T {
  const [, setTick] = useState(0);

  useEffect(() => {
    const listener = () => setTick((t) => t + 1);
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  }, []);

  const state: KrushiState = {
    currentSection: globalSection,
    setSection: setKrushiSection,
  };

  return selector(state);
}
