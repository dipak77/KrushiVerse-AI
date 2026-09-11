export type ResponseLanguage = "en" | "hi" | "mr";

/** Explicit selection wins. Auto detection is a heuristic, not a translation. */
export function resolveResponseLanguage(query: string, preferred: string = "auto", previousLanguage?: string, resuming = false): ResponseLanguage {
  if (preferred === "en" || preferred === "hi" || preferred === "mr") return preferred;
  const previous = previousLanguage === "en" || previousLanguage === "hi" || previousLanguage === "mr" ? previousLanguage : undefined;
  if (resuming && previous) return previous;
  const words = new Set(query.toLowerCase().split(/[\s,?.!;:|()[\]{}<>"']+/));
  const hi = ["है", "हैं", "क्या", "कैसे", "बताओ", "बताइए", "फसल", "मौसम", "सिंचाई", "किसान", "hai", "hain", "kya", "kaise", "batao", "fasal"].filter(w => words.has(w)).length;
  const mr = ["आहे", "आहेत", "काय", "कसे", "सांगा", "पिके", "हवामान", "फवारणी", "शेतकरी", "ahe", "kay", "kase", "sanga", "shetkari", "pik"].filter(w => words.has(w)).length;
  if (hi > mr) return "hi";
  if (mr === hi && previous && (words.size <= 3 || /^(और|उसी|फिर|आणि|मग)\s/.test(query))) return previous;
  if (mr > hi || /[\u0900-\u097F]/.test(query)) return "mr";
  return "en";
}

export function safeWebUrl(value: string | undefined): string | undefined {
  try {
    const url = new URL(value || "");
    return ["https:", "http:"].includes(url.protocol) && !url.username && !url.password ? url.href : undefined;
  } catch { return undefined; }
}
