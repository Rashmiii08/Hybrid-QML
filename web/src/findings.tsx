import { type Repeated, mean, pct } from './api';
import { Metric, Notice } from './ui';

export const fullWorkbookMethods = [
  { label: 'Original adaptive QAMO-FS', match: 'Original adaptive QAMO-FS' },
  { label: 'Repeated-inner QAMO-FS', match: 'Repeated-inner adaptive QAMO-FS' },
  { label: 'Four-feature ANOVA QSVC', match: 'Repeated-inner ANOVA QSVC', budget: 4 },
];

export function workbookSeries(data: Repeated) {
  const series = [];
  for (const method of fullWorkbookMethods) {
    const scores = data.folds.flatMap(fold => {
      const result = fold.results.find(row => row.method === method.match &&
        (!method.budget || row.budget === method.budget));
      return result ? [result.metrics.balanced_accuracy] : [];
    });
    if (!scores.length || scores.length !== data.folds.length || !scores.every(Number.isFinite)) return null;
    series.push({ label: method.label, scores });
  }
  return series;
}

export function signedDifference(data: Repeated) {
  const diff = mean(data.folds.map(f => f.difference)) * 100;
  return (diff >= 0 ? '+' : '') + diff.toFixed(2);
}

export function WorkbookScores({ data }: { data: Repeated }) {
  const series = workbookSeries(data);
  if (!series) return <Notice>The study report lacks a matched fold score.</Notice>;
  return <>
    <div className="metrics-grid three">
      {series.map(m => <Metric key={m.label} label={m.label} value={pct(mean(m.scores))} />)}
    </div>
    <p className="muted">Mean balanced accuracy across five shared outer folds. Repeated inner validation changed the mean by <strong>{signedDifference(data)} percentage points</strong>. The workbook has informed earlier studies, so these results are exploratory.</p>
  </>;
}
