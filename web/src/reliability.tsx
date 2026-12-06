import { useState } from 'react';
import { FlaskConical } from 'lucide-react';
import { CartesianGrid, Legend, ReferenceLine, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from 'recharts';
import { pct, request, useApi } from './api';
import { Chart } from "./chart";
import { ActionLink, Loading, Metric, Notice, Title } from './ui';

type Scores = Record<string, number | null>;
type Summary = { mean: Scores; sd: Scores; confusion_matrix: number[][] };
type Model = {
  uncalibrated_default?: Summary; calibrated_default: Summary;
  curve: (Summary & { target: number })[];
};
type Reliability = {
  records: number; outer_folds: number; models: Record<string, Model>;
  calibration: Record<string, { probability: number; observed: number; count: number }[]>;
  agreement: Summary; disagreement_counts: Record<string, number>;
};
const colors = ['#087f76', '#7150c5', '#285485', '#a95124'];
const proportion = (value: number) => Math.round(value * 100) + '%';
const percent = (value: number | null | undefined) => value == null ? '—' : pct(value);
const decimal = (value: number | null | undefined) => value == null ? '—' : value.toFixed(4);

function PerformanceCards({ scores }: { scores: Scores }) {
  return <div className="metrics-grid">
    <Metric label="Observed coverage" value={percent(scores.coverage)} />
    <Metric label="Accuracy" value={percent(scores.accuracy)} />
    <Metric label="Balanced accuracy" value={percent(scores.balanced_accuracy)} />
    <Metric label="Classification error" value={percent(scores.risk)} />
  </div>;
}

export function ReliabilityResearch() {
  const study = useApi<Reliability>('reliability/research');
  const [name, setName] = useState('Full logistic');
  const [target, setTarget] = useState(.8);
  if (study.loading) return <Loading />;
  if (!study.data) return <Notice retry={study.retry}>{study.error}</Notice>;
  const model = study.data.models[name];
  const retained = model.curve.find(row => row.target === target) ?? model.curve[0];
  const baseline = model.uncalibrated_default?.mean.brier;
  const fullPolicy = model.curve.find(row => row.target === 1)?.mean;
  return <>
    <p>Exploratory results from {study.data.outer_folds} outer folds of the previously studied {study.data.records}-record workbook.</p>
    <div className="filters">
      <label className="field"><span>Reliability model</span><select value={name} onChange={e => setName(e.target.value)}>
        {Object.keys(study.data.models).map(key => <option key={key}>{key}</option>)}
      </select></label>
      <label className="field"><span>Training-policy coverage target</span><select value={target}
        onChange={e => setTarget(Number(e.target.value))}>
        {model.curve.filter(row => row.target < 1).map(row => <option key={row.target} value={row.target}>{proportion(row.target)}</option>)}
      </select></label>
    </div>
    <div className="evaluation-grid">
    <section className="evaluation-card"><h3>Full coverage · calibrated default</h3>
    <PerformanceCards scores={model.calibrated_default.mean} />
    <p className="muted">Native Brier score {decimal(baseline)} · after calibration {decimal(model.calibrated_default.mean.brier)}.
      Lower Brier loss means better probability estimates on average. A missing native score means no native probability was evaluated.</p>
    {fullPolicy && <p className="muted">At the tuned threshold with full coverage, balanced accuracy was {percent(fullPolicy.balanced_accuracy)}.</p>}
    </section>
    <section className="evaluation-card retained-card"><h3>Retained cases · tuned abstention</h3>
    <PerformanceCards scores={retained.mean} />
    <p className="muted">{proportion(target)} was the policy-set target. Observed outer-fold coverage can differ. Retained scores exclude abstentions and may describe different cases across models.</p>
    <p className="muted">At this operating point, sensitivity was {percent(retained.mean.sensitivity)} and specificity was {percent(retained.mean.specificity)}.</p>
    </section>
    </div>
    <section className="study-chart"><h3>Risk–coverage comparison</h3>
    <Chart label="Observed coverage versus retained classification error"><ScatterChart margin={{ right: 18 }}>
      <CartesianGrid stroke="#dbe5eb" />
      <XAxis type="number" dataKey="coverage" name="Coverage" domain={[.5, 1]} tickFormatter={proportion} />
      <YAxis type="number" dataKey="risk" name="Error" tickFormatter={proportion} />
      <Tooltip formatter={(n: number) => pct(n)} /><Legend />
      {[...new Set(['Full logistic', 'Classical average', 'Hybrid average', name])].map((key, index) =>
        <Scatter key={key} name={key} data={study.data!.models[key].curve.map(row => row.mean)}
          fill={colors[index]} line isAnimationActive={false} />)}
    </ScatterChart></Chart>
    </section>
    <section className="study-chart"><h3>Full-logistic calibration</h3>
    <Chart label="Model probability versus recorded positive fraction"><ScatterChart margin={{ right: 18 }}>
      <CartesianGrid stroke="#dbe5eb" />
      <XAxis type="number" dataKey="probability" name="Mean probability" domain={[0, 1]} tickFormatter={proportion} />
      <YAxis type="number" dataKey="observed" name="Observed fraction" domain={[0, 1]} tickFormatter={proportion} />
      <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#718399" strokeDasharray="5 5" />
      <Tooltip formatter={(n: number) => pct(n)} /><Legend />
      {Object.entries(study.data.calibration).map(([key, rows], index) =>
        <Scatter key={key} name={key} data={rows} fill={colors[index]} line isAnimationActive={false} />)}
    </ScatterChart></Chart>
    <p className="muted">These are pooled bins from outer predictions. The study did not establish clinical reliability or quantum superiority.</p>
    </section>
  </>;
}

type Examples = {
  fold: number; target_coverage: number; policy_version?: string;
  examples: { id: string; fields: { label: string; value: number | string | null }[] }[];
};
type Decision = { state: 'positive' | 'negative' | 'abstained' };

export function ReliabilityAssessment() {
  const catalog = useApi<Examples>('reliability/examples');
  const [selected, setSelected] = useState('classification');
  const [result, setResult] = useState<Decision | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const example = catalog.data?.examples.find(item => item.id === selected);

  async function assess() {
    setBusy(true); setResult(null); setError('');
    try {
      setResult(await request<Decision>('reliability/assess', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ example_id: selected }),
      }));
    } catch (err) {
      setError((err as Error).message);
    } finally { setBusy(false); }
  }

  return <>
    <Title title="Reliability assessment" description="Run a verified classical model and abstention policy on a fixed fictional example." />
    <section className="panel reliability-intro">
      <p className="eyebrow">SELECTIVE CLASSIFICATION</p>
      <h2>Sometimes the model declines to classify.</h2>
      <p>Abstention means the score fell inside a saved uncertainty margin. The model returns no class for that example. Research demonstration only. The output cannot confirm or rule out PCOS.</p>
      <ActionLink to="research/reliability">Explore the aggregate study</ActionLink>
    </section>
    <section className="panel">
      {catalog.loading && <Loading />}
      {catalog.error && <Notice retry={catalog.retry}>{catalog.error}</Notice>}
      {catalog.data && example && <>
        <h2>Fictional profile</h2>
        <p>Full-symptom logistic regression from study fold {catalog.data.fold}. The policy targeted {proportion(catalog.data.target_coverage)} coverage on its policy-fitting partition.</p>
        {catalog.data.policy_version && <p className="policy-meta">Policy <code>{catalog.data.policy_version}</code></p>}
        <label className="field"><span>Example</span><select aria-label="Example" disabled={busy} value={selected}
          onChange={e => { setSelected(e.target.value); setResult(null); setError(''); }}>
          {catalog.data.examples.map(item => <option key={item.id} value={item.id}>
            {item.id === 'classification' ? 'Classification example' : 'Abstention example'}
          </option>)}
        </select></label>
        <div className="reliability-controls">
          <button type="button" className="button primary" disabled={busy} onClick={assess}>
            <FlaskConical size={16} /> {busy ? 'Running saved policy…' : 'Run reliability assessment'}
          </button>
          {error && <Notice>{error}</Notice>}
        </div>
        {result && <div className={'result-banner reliability-decision' + (result.state === 'abstained' ? ' abstained' : '')} role="status">
          <FlaskConical size={22} /><div><h2>{result.state === 'abstained' ? 'Abstained · no class assigned'
            : result.state === 'positive' ? 'Experimental PCOS-positive class' : 'Experimental PCOS-negative class'}</h2>
            <p>{result.state === 'abstained' ? 'The model score was inside the saved uncertainty margin.' :
              'The model score was outside the saved uncertainty margin.'}</p>
          </div>
        </div>}
        <details className="feature-details">
          <summary>View fictional input values</summary>
          <dl className="review-list">{example.fields.map(field => <div key={field.label}>
            <dt>{field.label}</dt><dd>{field.value ?? 'Unknown'}</dd>
          </div>)}</dl>
          <p className="muted">Omitted fields are unknown and use the pipeline’s saved preprocessing.</p>
        </details>
      </>}
    </section>
    <ActionLink to="assessment">Original assessment</ActionLink>
  </>;
}
