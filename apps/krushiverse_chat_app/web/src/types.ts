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
}

export interface PremiumBlock {
  title?: string;
  direct_answer?: string;
  type?: string;
  sections?: PremiumSection[];
  reference?: string;
  raw_clean?: string;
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
  premium?: PremiumBlock;
  think?: string;
  mode?: string;
  latency_ms?: number;
  free_tier?: FreeTierInfo;
  model_variant?: string;
}

export type ViewMode = "overview" | "chat";
