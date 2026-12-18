import { useEffect, useState } from 'react';

export type Metrics = Record<string, number>;
export type Model = {
  id: string; model: string; scenario: string; cohort: string; features: string[];
  available: boolean; metrics: Metrics; train_count: number; test_count: number;
  train_seconds: number; inference_seconds: number; qubits: number | null;
  confusion_matrix: number[][];
};
export type Feature = {
  name: string; label: string; kind: 'number' | 'category'; choices: Record<string, string>;
  observed_range: [number, number] | null; example: number | null; unit: string; guidance: string;
};
export type InputIssue = {
  kind: 'invalid' | 'conflict' | 'unusual' | 'outside' | 'missing' | 'context' | 'unsupported';
  code: string; fields: string[]; message: string; blocking: boolean;
  reference: { title: string; url: string; context: string } | null;
};
export type Validation = { version: string; can_predict: boolean; issues: InputIssue[] };
export class InputValidationError extends Error {
  constructor(message: string, readonly validation: Validation) { super(message); }
}
export type Dataset = {
  records: number; classes: Record<string, number>; sheet: string; columns: number;
  missing: Record<string, number>; duplicates: number; outliers: Record<string, number>;
  correlations: Record<string, Record<string, number | null>>;
};
export type LocalExplanation = {
  reference_score: number; raw_score: number;
  contributions: { feature: string; label: string; contribution: number }[];
};
export type Result = {
  experimental_class: string; imputed_fields: string[]; outside_observed_range: string[];
  validation: Validation; receipt?: string; local_explanation?: LocalExplanation | null;
};
export type Gate = { name: string; wires: number[]; parameters: string[] };
export type Circuit = {
  qubits: number; depth: number; gates: Gate[]; features: string[];
  configuration: { repetitions: number; entanglement: string };
};
export type Pair = {
  budget: number; train_count: number; test_count: number; features: string[]; selector: string;
  models: { name: string; metrics: Metrics; fit_seconds: number; prediction_seconds: number;
    circuit: Circuit['configuration'] | null }[];
};
export type ResearchRow = {
  method: string; model: string; budget: number; qubits: number; features: string[];
  kernel_seconds: number; train_seconds: number; inference_seconds: number; metrics: Metrics;
};
export type Repeated = {
  records: number; folds: { fold: number; difference: number; original_seconds: number;
    repeated_seconds: number; results: ResearchRow[] }[];
};
export type Qamo = {
  records: number; results: (ResearchRow & { fold: number })[];
  frontiers: { fold: number; candidates: { budget: number; recipe: string; stability: number;
    work: number; balanced_accuracy: number; sensitivity: number }[] }[];
};
export type Importance = { feature: string; mean: number; std: number };
export const pct = (value: number) => (value * 100).toFixed(2) + '%';
export const mean = (values: number[]) => values.reduce((sum, n) => sum + n, 0) / values.length;
export const scenarioName: Record<string, string> = {
  symptoms: 'Symptom & demographic', clinical: 'Clinical without AMH or ultrasound',
  diagnostic_assisted: 'Diagnostic-assisted',
};
export const modelName = (m: Model) =>
  `${m.model} · ${scenarioName[m.scenario] ?? m.scenario} · ${m.features.length} features · ${m.cohort === 'matched' ? 'matched' : 'full holdout'}`;
export const metrics = {
  balanced_accuracy: 'Balanced accuracy', sensitivity: 'Sensitivity', specificity: 'Specificity',
  f1: 'F1 score', accuracy: 'Accuracy', precision: 'Precision', roc_auc: 'ROC AUC',
};

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch('/api/' + path, init);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    if (body.validation) throw new InputValidationError(body.detail, body.validation);
    throw new Error(typeof body.detail === 'string' ? body.detail : 'Cannot reach the local API. Check that FastAPI is running.');
  }
  return response.json();
}

export function useApi<T>(path: string | null) {
  const [state, setState] = useState<{ path: string | null; data?: T; error?: string }>({ path: null });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    request<T>(path, { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setState({ path, data });
    }).catch(error => {
      if (!controller.signal.aborted) setState({ path, error: error.message });
    });
    return () => controller.abort();
  }, [path, attempt]);
  const current = path === state.path ? state : { path };
  return { ...current, loading: !!path && !current.data && !current.error,
    retry: () => { setState({ path }); setAttempt(n => n + 1); } };
}
