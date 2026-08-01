export interface WorkerAgent {
  id: string;
  index: string;
  name: string;
  role: string;
}

export const WORKER_AGENTS: WorkerAgent[] = [
  { id: "agent-1", index: "01", name: "DataScoutAgent", role: "Crawls & ingests multi-source agri data" },
  { id: "agent-2", index: "02", name: "DataQualityManager", role: "Filters noise & validates schema integrity" },
  { id: "agent-3", index: "03", name: "DataRefineryAgent", role: "Synthesizes instruction QA pairs" },
  { id: "agent-4", index: "04", name: "TokenizerTrainer", role: "Trains 32k BPE multilingual tokenizer" },
  { id: "agent-5", index: "05", name: "PretrainerAgent", role: "Orchestrates GPU pretraining loop" },
  { id: "agent-6", index: "06", name: "ReleaseDeployer", role: "Quantizes & publishes release tags" },
  { id: "agent-7", index: "07", name: "SelfLearningPlanner", role: "Analyzes QA gaps & plans next iteration" },
];
