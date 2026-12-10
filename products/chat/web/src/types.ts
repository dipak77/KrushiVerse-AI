export type Role = "user" | "assistant" | "error";

export interface ChatMessage {
  role: Role;
  content: string;
  data?: ChatResponse | null;
  error?: boolean;
  failedQuery?: string;
  failedImage?: string;
  id?: string;
  imageUrl?: string;
  imageBase64?: string;
  timestamp?: number;
  status?: "sent" | "delivered" | "received";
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

export interface WeatherHourlySlot {
  time?: string;
  temp?: number | null;
  precip_prob?: number | null;
  precip_mm?: number | null;
  weathercode?: number | null;
  is_day?: number;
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
  humidity?: number | null;
  apparent_temp?: number | null;
  is_day?: number;
  total_rain_mm?: number | null;
  rainy_days?: number | null;
  hours?: WeatherHourlySlot[];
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
  id?: string;
  url: string;
  title: string;
  stage:
    | "symptom"
    | "reference"
    | "healthy_reference"
    | "diagnostic_reference"
    | "early_symptom"
    | "established_symptom"
    | "severe_symptom"
    | "recovery_reference"
    | "initial"
    | "moderate"
    | "severe";
  caption?: string;
  symptoms?: string;
  signs?: string | string[];
  credit?: string;
  tag?: string;
  evidence?: "field_photo" | "illustration" | "guidance_only";
  confidence?: number;
  evidence_url?: string;
  license?: string;
}

export type ChatResponseKind =
  | "crop_disease"
  | "fertilizer"
  | "irrigation"
  | "crop_advisory"
  | "weather"
  | "market"
  | "scheme"
  | "identity"
  | "greeting"
  | "general";

export type ResponseModuleType =
  | "action_plan"
  | "stage_gallery"
  | "treatment_options"
  | "nutrition_plan"
  | "input_requirements"
  | "checklist"
  | "forecast"
  | "market_data"
  | "eligibility_steps"
  | "key_points"
  | "notice";

export interface ResponseItem {
  id: string;
  label?: string;
  detail?: string;
  timing?: string;
  why?: string;
  caution?: string;
  category?: "chemical" | "cultural_biological" | "management" | "safety" | string;
  value?: string;
  unit?: string;
}

export interface CropHealthStage {
  id: string;
  label: string;
  sequence: number;
  state: PlantVisualImage["stage"];
  evidence: "field_photo" | "illustration" | "guidance_only";
  signs?: string[];
  image?: PlantVisualImage;
}

export interface ResponseModule {
  id: string;
  type: ResponseModuleType;
  title: string;
  summary?: string;
  tone?: string;
  items?: ResponseItem[];
  stages?: CropHealthStage[];
}

export interface ResponseSource {
  excerpt?: string;
  source_id?: string;
  fetched_at?: string;
  id: string;
  title: string;
  publisher?: string;
  url?: string;
  score?: number | null;
  evidence_level?: string;
}

export interface ResponseSuggestion {
  id: string;
  label: string;
  query: string;
  kind?: string;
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

export interface VisionFeaturesTelemetry {
  width?: number | null;
  height?: number | null;
  vegetation_ratio?: number | null;
  lesion_coverage_pct?: number | null;
  necrosis_pct?: number | null;
  chlorosis_pct?: number | null;
  powdery_white_pct?: number | null;
  rust_orange_pct?: number | null;
  lesion_spot_count?: number | null;
  spatial_pattern?: string | null;
  visual_syndrome?: string | null;
  organ_type?: string | null;
  organ_confidence?: number | null;
  organ_bbox?: number[] | null;
  blur_score?: number | null;
  blur_flag?: boolean;
  brightness?: number | null;
  exposure_flag?: "ok" | "dark" | "bright" | string | null;
  is_plant?: boolean;
  model?: string;
  route_taken?: string;
  verified_by_vlm?: boolean;
  quality_flags?: string[];
}

export interface SearchImage { source_id?: string; title?: string; url: string; image_url: string; }

export interface ChatResponse {
  search_images?: SearchImage[];
  grounding?: { status?: string; [key: string]: unknown };
  grounded?: boolean;
  outcome?: "COMPLETED" | "DEGRADED" | "INTERRUPTED" | "ERROR";
  session_id?: string;
  interrupt?: unknown;
  trace_events?: { node?: string; status?: string; tool?: string }[];
  id?: string;
  schema_version?: "2.0" | string;
  response_id?: string;
  request_id?: string;
  user_query?: string;
  status?: "complete" | "needs_context" | "needs_more_photos" | "unavailable" | "error";
  kind?: ChatResponseKind;
  language?: string;
  context?: { crop?: string | null; location?: string | null };
  summary?: {
    title?: string;
    answer?: string;
    confidence?: { level?: string; score?: number | null; basis?: string; note?: string };
    urgency?: string;
  };
  modules?: ResponseModule[];
  sources?: ResponseSource[];
  safety?: { level?: string; notices?: string[]; escalation?: string };
  suggestions?: ResponseSuggestion[];
  trace?: { mode?: string; model?: string; neural?: boolean; cached?: boolean; latency_ms?: number | null };
  answer?: string;
  answer_clean?: string;
  images?: PlantVisualImage[];
  premium?: PremiumBlock;
  think?: string;
  mode?: string;
  latency_ms?: number;
  free_tier?: FreeTierInfo;
  model_variant?: string;
  is_vision_diagnosis?: boolean;
  is_neural_cv?: boolean;
  is_heuristic?: boolean;
  needs_more_photos?: boolean;
  is_healthy?: boolean;
  confidence_score?: number | null;
  severity_percentage?: number | null;
  severity_measured?: boolean;
  lesion_spots?: number | null;
  organ_detected?: string | null;
  organ_bbox?: number[] | null;
  visual_syndrome?: string | null;
  visual_reasoning?: string | null;
  route_taken?: string | null;
  crop_id?: string | null;
  disease_id?: string | null;
  photo_quality?: "ok" | "poor" | string;
  quality_flags?: string[];
  vision_features?: VisionFeaturesTelemetry | null;
  offline_fallback?: boolean;
}

export type ViewMode = "overview" | "chat";
