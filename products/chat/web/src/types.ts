export type Role = "user" | "assistant";

export interface ChatMessage {
  role: Role;
  content: string;
  data?: ChatResponse | null;
}

export interface Session {
  id: string;
  title: string;
  messages: ChatMessage[];
  updatedAt?: number;
}

export interface UserInfo {
  uid: string;
  displayName: string;
  email: string;
  photoURL: string;
  provider: string;
  isDemo?: boolean;
  verified?: boolean;
}

export interface PremiumSection {
  title?: string;
  content?: string;
  color?: string;
  icon?: string;
}

export interface WeatherForecastDay {
  date?: string;
  max_temp?: number | null;
  min_temp?: number | null;
  precipitation?: number | null;
  precip_prob?: number | null;
  wind_max?: number | null;
  condition?: string;
  weathercode?: number | null;
}

export interface WeatherForecast {
  city?: string;
  region?: string;
  current_temp?: number | null;
  current_condition?: string;
  weathercode?: number | null;
  high?: number | null;
  low?: number | null;
  precip_today_mm?: number | null;
  precip_prob_today?: number | null;
  wind_kmh?: number | null;
  total_rain_mm?: number | null;
  rainy_days?: number | null;
  days?: WeatherForecastDay[];
  narrative?: string;
  farm_tip?: string;
  provider?: string;
}

export interface PremiumMeta {
  intent?: string;
  latency_ms?: number;
  latency_class?: string;
  model_name?: string;
  model_variant?: string;
  neural?: boolean;
  cache_hit?: boolean;
  mode?: string;
  source?: string;
  city?: string;
  crop?: string;
  note?: string;
  total_rain_mm?: number;
  rainy_days?: number;
  farm_tip?: string;
  ask_city_hint?: boolean;
  forecast?: WeatherForecast;
}

export interface PlantVisualImage {
  url: string;
  title: string;
  caption?: string;
  symptoms?: string;
  credit?: string;
  tag?: string;
}

export interface GroundedQuestionItem {
  text: string;
  query: string;
  icon?: string;
  category?: string;
}

export interface PremiumBlock {
  title?: string;
  direct_answer?: string;
  type?: string;
  sections?: PremiumSection[];
  images?: PlantVisualImage[];
  reference?: string;
  raw_clean?: string;
  grounded_questions?: GroundedQuestionItem[];
  meta?: PremiumMeta;
}

export interface FreeTierInfo {
  unlimited?: boolean;
  usage?: number;
  limit?: number | null;
  remaining?: number;
  backend?: string;
}

export interface ChatResponse {
  answer?: string;
  answer_clean?: string;
  images?: PlantVisualImage[];
  premium?: PremiumBlock;
  think?: string;
  mode?: string;
  latency_ms?: number;
  free_tier?: FreeTierInfo;
  model_variant?: string;
}

export type ViewMode = "overview" | "chat";
