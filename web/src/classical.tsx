import { useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, Tooltip, XAxis, YAxis } from 'recharts';
import { pct, useApi } from './api';
import { Chart } from './chart';
import { Loading, Notice } from './ui';

type ModelSummary = {
  mean: Record<string, number>; sd: Record<string, number>;
  confusion_matrix: number[][]; mean_train_seconds: number; mean_prediction_seconds: number;
};
export type ClassicalStudy = {
  records: number; outer_folds: number;
  scenarios: Record<string, { models: Record<string, ModelSummary>; permutation_importance: Record<string, number> }>;
};

export function ClassicalOptimization() {
  const study = useApi<ClassicalStudy>('research/classical');
  const [scenario, setScenario] = useState('symptoms');
  if (study.loading) return <Loading />;
  if (!study.data) return <Notice retry={study.retry}>{study.error}</Notice>;
  const selected = study.data.scenarios[scenario];
  const rows = Object.entries(selected.models).map(([name, item]) => ({
    name, accuracy: item.mean.accuracy, balanced: item.mean.balanced_accuracy,
    sensitivity: item.mean.sensitivity, specificity: item.mean.specificity,
    sd: item.sd.balanced_accuracy, fit: item.mean_train_seconds, predict: item.mean_prediction_seconds,
  }));
  return <>
    <p>{study.data.outer_folds}-fold nested cross-validation on {study.data.records} records. These exploratory results use a different evaluation design from the original holdout and the matched QSVC comparisons.</p>
    <label className="field"><span>Optimization scenario</span><select value={scenario} onChange={e => setScenario(e.target.value)}>
      <option value="symptoms">Symptom-only</option><option value="diagnostic_assisted">Diagnostic-assisted</option>
    </select></label>
    <Chart height={rows.length * 42 + 94} label="Classical nested cross-validation metrics"><BarChart data={rows} layout="vertical" margin={{ right: 18 }}>
      <CartesianGrid stroke="#30344b" horizontal={false} />
      <XAxis type="number" domain={[0, 1]} tickFormatter={n => Math.round(n * 100) + '%'} />
      <YAxis type="category" width={110} dataKey="name" interval={0} tick={{ fontSize: 11 }} />
      <Tooltip formatter={(n: number) => pct(n)} /><Legend />
      <Bar isAnimationActive={false} dataKey="accuracy" name="Accuracy" fill="#77dfd3" />
      <Bar isAnimationActive={false} dataKey="balanced" name="Balanced accuracy" fill="#b099ff" />
    </BarChart></Chart>
    <div className="table-wrap" tabIndex={0}><table><thead><tr>{['Model', 'Accuracy', 'Balanced accuracy', 'Sensitivity', 'Specificity', 'Fold SD (balanced)', 'Fit (s)', 'Prediction (s)'].map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{rows.map(row => <tr key={row.name}><th scope="row">{row.name}</th>
        {[row.accuracy, row.balanced, row.sensitivity, row.specificity, row.sd].map((n, i) => <td key={i}>{pct(n)}</td>)}
        <td>{row.fit.toFixed(4)}</td><td>{row.predict.toFixed(4)}</td></tr>)}</tbody></table></div>
  </>;
}
