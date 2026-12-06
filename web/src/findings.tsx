import { type Repeated, mean, pct } from './api';
import { Metric } from './ui';

export const fullWorkbookMethods = [
  { label: 'Original adaptive QAMO-FS', match: 'Original adaptive QAMO-FS' },
  { label: 'Repeated-inner QAMO-FS', match: 'Repeated-inner adaptive QAMO-FS' },
  { label: 'Four-feature ANOVA QSVC', match: 'Repeated-inner ANOVA QSVC', budget: 4 },
];

export function WorkbookScores({ data }: { data: Repeated }) {
  const diff = mean(data.folds.map(f => f.difference)) * 100;
  return <>
    <div className="metrics-grid three">
      {fullWorkbookMethods.map(m => <Metric key={m.label} label={m.label} value={pct(mean(data.folds.flatMap(f => f.results
        .filter(r => r.method === m.match && (!m.budget || m.budget === r.budget)).map(r => r.metrics.balanced_accuracy))))} />)}
    </div>
    <p className="muted">Mean balanced accuracy across five shared outer folds. Repeated inner validation changed the mean by <strong>{diff >= 0 ? '+' : ''}{diff.toFixed(2)} percentage points</strong>. The workbook has informed earlier studies, so these results are exploratory.</p>
  </>;
}
