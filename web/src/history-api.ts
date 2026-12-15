import { request, type Metrics, type Validation } from './api';
import { accountHeaders } from './auth';

export const historyPath = 'auth/assessments';

export function historyRequest<T>(suffix: string, method: 'POST' | 'DELETE', csrf: string, body?: object, signal?: AbortSignal) {
  return request<T>(historyPath + suffix, {
    method, mode: 'same-origin', credentials: 'same-origin', redirect: 'error', cache: 'no-store', signal,
    headers: accountHeaders(csrf, !!body), body: body && JSON.stringify(body),
  });
}

type Outcome = { kind: 'benchmark' | 'reliability'; classification: string };
export type HistorySummary = Outcome & {
  id: string; created_at: number; model_name: string; scenario: string; warnings: string[]; warning_count: number;
};
export type HistoryList = { entries: HistorySummary[]; limit: number };

type SavedField = { name: string; label: string; unit: string; value: number | null; choice: string | null };
type RunContext = {
  version: number; disease: 'PCOS'; evaluated_at: number; model_id: string; model_name: string; scenario: string;
  artifact_sha256: string; report_sha256: string; inputs: SavedField[]; validation: Validation;
};
export type Snapshot = RunContext & ({
  kind: 'benchmark'; classification: string; cohort: string; train_count: number; test_count: number;
  qubits: number | null; metrics: Metrics;
} | {
  kind: 'reliability'; classification: 'positive' | 'negative' | 'abstained'; example_id: string;
  fold: number; target_coverage: number; policy_version: string;
});
export type HistoryEntry = { id: string; created_at: number; snapshot: Snapshot };

export function assessmentType(run: Outcome) {
  if (run.kind === 'benchmark') return 'Saved-model classification';
  return run.classification === 'abstained' ? 'Reliability abstention' : 'Reliability classification';
}

export function recordedOutcome(run: Outcome) {
  if (run.kind === 'benchmark') return run.classification;
  if (run.classification === 'abstained') return 'Abstained · no class assigned';
  return run.classification === 'positive' ? 'PCOS-positive class' : 'PCOS-negative class';
}
