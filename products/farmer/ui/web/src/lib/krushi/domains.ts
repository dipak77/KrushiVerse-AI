export interface Domain {
  id: string;
  name: string;
  native: string;
  weight: number;
  description: string;
  sources: string[];
  color: string;
}

export const DOMAINS: Domain[] = [
  {
    id: "agri-core",
    name: "Agri Core Advisory",
    native: "कृषी सल्ला आणि पीक मार्गदर्शन",
    weight: 40,
    description: "Package of Practices, crop pathology, soil health management, IPM pest control, and regional irrigation calendars.",
    sources: ["ICAR", "KVK Handbooks", "State Agri Univ", "CIBRC"],
    color: "#8fd96c",
  },
  {
    id: "schemes-mandi",
    name: "Schemes & Mandi Rates",
    native: "शासकीय योजना व बाजारभाव",
    weight: 20,
    description: "PM-KISAN, PMFBY crop insurance, Rythu Bandhu, and real-time APMC Mandi prices via data.gov.in (Agmarknet).",
    sources: ["data.gov.in", "Agmarknet", "PM-KISAN", "APMC"],
    color: "#f4c04b",
  },
  {
    id: "climate-weather",
    name: "Climate & Weather",
    native: "हवामान व हवामान अंदाज",
    weight: 15,
    description: "Live Open-Meteo microclimate alerts, rainfall predictions, temperature forecasts, and frost/drought advisories.",
    sources: ["IMD", "Open-Meteo", "Sat-Feeds", "Agro-Met"],
    color: "#5db9e8",
  },
  {
    id: "multilingual-qa",
    name: "Multilingual Agri QA",
    native: "बहुभाषिक प्रश्नोत्तरी (मराठी, हिंदी, English)",
    weight: 15,
    description: "Curated parallel conversational data in Marathi, Hindi, and Indian English for seamless farmer dialogue.",
    sources: ["KVK QA", "Expert Transcripts", "Agri Stack"],
    color: "#a78bfa",
  },
  {
    id: "general-reasoning",
    name: "General Reasoning",
    native: "सामान्य तर्क आणि गणित",
    weight: 10,
    description: "Dosage calculations, yield estimation math, unit conversions (acres to guntha/hectare), and general reasoning.",
    sources: ["Agri Math", "Fin-Agri", "Open Data"],
    color: "#f472b6",
  },
];
