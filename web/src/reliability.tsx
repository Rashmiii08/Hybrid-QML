import { useEffect, useRef, useState } from 'react';
import { CirclePause, FlaskConical, LoaderCircle, ScanLine } from 'lucide-react';
import { CartesianGrid, Legend, ReferenceDot, ReferenceLine, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from 'recharts';
import { type LocalExplanation, pct, request, useApi } from './api';
import { Chart } from "./chart";
import { ActionLink, Loading, Notice, Title } from './ui';
import { historyRequest } from './history-api';
import { PredictionExplanation } from './prediction-explanation';
import { SaveDemoAssessment } from './save-assessment';
import './reliability.css';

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
const colors = ['#83e7d4', '#bba6ff', '#ffad91', '#82befe'];
const proportion = (value: number) => Math.round(value * 100) + '%';
const percent = (value: number | null | undefined) => value == null ? '—' : pct(value);
const decimal = (value: number | null | undefined) => value == null ? '—' : value.toFixed(4);

function Performance({ scores, retained = false }: { scores: Scores; retained?: boolean }) {
  return <dl className="policy-scores">
    <div className="observed-coverage">
      <dt>Observed coverage</dt>
      <dd>{percent(scores.coverage)}
        {scores.coverage != null && <span aria-hidden="true" className="coverage-track">
          <span style={{ width: pct(scores.coverage) }} />
        </span>}
      </dd>
    </div>
    <div><dt>{retained ? 'Retained accuracy' : 'Accuracy'}</dt><dd>{percent(scores.accuracy)}</dd></div>
    <div><dt>Balanced accuracy</dt><dd>{percent(scores.balanced_accuracy)}</dd></div>
    <div><dt>Classification error</dt><dd>{percent(scores.risk)}</dd></div>
  </dl>;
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
  return <div className="reliability-study">
    <p>These exploratory results average {study.data.outer_folds} outer folds of the previously studied {study.data.records}-record workbook. Coverage is the share of records that receive a class.</p>
    <div className="filters">
      <label className="field"><span>Reliability model</span><select value={name} onChange={e => setName(e.target.value)}>
        {Object.keys(study.data.models).map(key => <option key={key}>{key}</option>)}
      </select></label>
      <label className="field"><span>Training-policy coverage target</span><select value={target}
        onChange={e => setTarget(Number(e.target.value))}>
        {model.curve.filter(row => row.target < 1).map(row => <option key={row.target} value={row.target}>{proportion(row.target)}</option>)}
      </select></label>
    </div>
    <div className="evaluation-grid" aria-live="polite">
      <section className="evaluation-card"><h3>Full coverage · calibrated default</h3>
      <Performance scores={model.calibrated_default.mean} />
      <p className="muted">Native Brier score {decimal(baseline)} · calibrated {decimal(model.calibrated_default.mean.brier)}.
        Lower scores indicate smaller average probability errors. {baseline == null && 'No native probability was evaluated.'}</p>
      {fullPolicy && <p className="muted">At the tuned threshold with full coverage, balanced accuracy was {percent(fullPolicy.balanced_accuracy)}.</p>}
      </section>
      <section className="evaluation-card retained-card"><h3>Retained cases · tuned abstention</h3>
      <Performance scores={retained.mean} retained />
      <p className="muted">The training target was {proportion(retained.target)} coverage. Scores exclude abstentions. The retained records can differ across models.</p>
      <p className="muted">At this operating point, sensitivity was {percent(retained.mean.sensitivity)} and specificity was {percent(retained.mean.specificity)}.</p>
      </section>
    </div>
    <section className="study-chart"><h3>Risk–coverage comparison</h3>
    <p className="muted">Each point pairs observed coverage (horizontal) with error among classified records (vertical). The ring marks the selected policy. All curves use tuned thresholds.</p>
    <Chart label="Observed coverage versus retained classification error"><ScatterChart margin={{ right: 18 }}>
      <CartesianGrid stroke="var(--line)" />
      <XAxis type="number" dataKey="coverage" name="Coverage" domain={[.5, 1]} ticks={[.5, .6, .7, .8, .9, 1]} tickFormatter={proportion} />
      <YAxis type="number" dataKey="risk" name="Error" tickFormatter={proportion} />
      <Tooltip isAnimationActive={false} formatter={(n: number) => pct(n)} /><Legend />
      {[...new Set(['Full logistic', 'Classical average', 'Hybrid average', name])].map((key, index) =>
        <Scatter key={key} name={key} data={study.data!.models[key].curve.map(row => row.mean)}
          fill={colors[index]} line isAnimationActive={false} />)}
      {retained.mean.coverage != null && retained.mean.risk != null &&
        <ReferenceDot x={retained.mean.coverage} y={retained.mean.risk} r={10} fill="none" stroke="var(--ink)" strokeWidth={1.5} isFront />}
    </ScatterChart></Chart>
    </section>
    <section className="study-chart"><h3>Full-logistic calibration</h3>
    <p className="muted">The diagonal marks perfect agreement between mean model probability (horizontal) and the observed positive fraction (vertical). This chart always shows full logistic regression.</p>
    <Chart label="Model probability versus recorded positive fraction"><ScatterChart margin={{ right: 18 }}>
      <CartesianGrid stroke="var(--line)" />
      <XAxis type="number" dataKey="probability" name="Mean probability" domain={[0, 1]} tickFormatter={proportion} />
      <YAxis type="number" dataKey="observed" name="Observed fraction" domain={[0, 1]} tickFormatter={proportion} />
      <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#718399" strokeDasharray="5 5" />
      <Tooltip isAnimationActive={false} formatter={(n: number) => pct(n)} /><Legend />
      {Object.entries(study.data.calibration).map(([key, rows], index) =>
        <Scatter key={key} name={key} data={rows} fill={colors[index]} line isAnimationActive={false} />)}
    </ScatterChart></Chart>
    <p className="muted">Points pool outer-fold predictions by probability range. Clinical reliability and any quantum advantage remain unverified.</p>
    </section>
  </div>;
}

type Examples = {
  fold: number; target_coverage: number; policy_version?: string;
  examples: { id: string; fields: { label: string; value: number | string | null }[] }[];
};
type Decision = {
  state: 'positive' | 'negative' | 'abstained'; receipt?: string; local_explanation?: LocalExplanation | null;
};

function CoverageSummary({ target }: { target: number }) {
  const study = useApi<Reliability>('reliability/research');
  if (study.loading) return <Loading />;
  if (!study.data) return <Notice retry={study.retry}>{study.error}</Notice>;
  const model = study.data.models['Full logistic'];
  const retained = model.curve.find(row => row.target === target);
  if (!retained) return <Notice>No matching coverage target in the saved study.</Notice>;
  const { coverage, accuracy, balanced_accuracy } = retained.mean;
  return <>
    <h2>Study coverage</h2>
    <p>Full logistic regression · {study.data.records} historical records · {study.data.outer_folds} outer folds</p>
    <div className="coverage-visual">
      {coverage != null && <div className="coverage-dial" style={{ background: `conic-gradient(var(--teal) ${pct(coverage)}, var(--line) 0)` }}>
        <strong>{pct(coverage)}</strong><span>classified</span>
      </div>}
      <p>The training target was {proportion(target)} coverage.
        {coverage != null && ` The model abstained on ${pct(1 - coverage)} of evaluation records on average.`}</p>
    </div>
    <dl className="policy-scores">
      <div><dt>Retained accuracy</dt><dd>{percent(accuracy)}</dd></div>
      <div><dt>Retained balanced accuracy</dt><dd>{percent(balanced_accuracy)}</dd></div>
    </dl>
    <p className="muted">Exploratory fold means exclude abstentions. They describe the study group only.</p>
    <ActionLink to="research/reliability">Explore the aggregate study</ActionLink>
  </>;
}

export function ReliabilityAssessment({ csrfToken, guestOnly }: { csrfToken: string | null; guestOnly: boolean }) {
  const catalog = useApi<Examples>('reliability/examples');
  const [selected, setSelected] = useState('classification');
  const [result, setResult] = useState<Decision | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  const example = catalog.data?.examples.find(item => item.id === selected);

  async function assess() {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setBusy(true); setResult(null); setError('');
    try {
      const input = { example_id: selected, explain: true };
      const output = csrfToken
        ? await historyRequest<Decision>('/run/reliability', 'POST', csrfToken, input, controller.signal)
        : await request<Decision>('reliability/assess', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(input), signal: controller.signal,
        });
      if (!controller.signal.aborted) setResult(output);
    } catch (err) {
      if (!controller.signal.aborted) setError((err as Error).message);
    } finally {
      active.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  return <>
    <Title title="Reliability assessment" description="The saved model abstains when a calibrated score falls inside its uncertainty margin." />
    <div className="policy-layout">
      <section className="panel policy-demo">
        {catalog.loading && <Loading />}
        {catalog.error && <Notice retry={catalog.retry}>{catalog.error}</Notice>}
        {catalog.data && example && <>
          <h2>Fictional profile</h2>
          <p>Calibrated full-symptom logistic regression · study fold {catalog.data.fold} · historical PCOS labels</p>
          <label className="field"><span>Example</span><select aria-label="Example" disabled={busy} value={selected}
            onChange={e => { setSelected(e.target.value); setResult(null); setError(''); }}>
            {catalog.data.examples.map(item => <option key={item.id} value={item.id}>
              {item.id === 'classification' ? 'Classification example' : 'Abstention example'}
            </option>)}
          </select></label>
          <div className="reliability-controls">
            <button type="button" className="button primary" disabled={busy} onClick={assess}>
              {busy ? <><LoaderCircle size={17} className="policy-spinner" /> Running saved policy…</> : <><FlaskConical size={17} /> Run reliability assessment</>}
            </button>
            {error && <Notice>{error}</Notice>}
          </div>
          {result && <div className={'result-banner reliability-decision' + (result.state === 'abstained' ? ' abstained' : '')} role="status">
            {result.state === 'abstained' ? <CirclePause size={23} /> : <ScanLine size={23} />}
            <div><h2>{result.state === 'abstained' ? 'Abstained · no class assigned'
              : result.state === 'positive' ? 'Experimental PCOS-positive class' : 'Experimental PCOS-negative class'}</h2>
              <p>{result.state === 'abstained' ?
                'The calibrated score fell within the saved uncertainty margin around the decision threshold. The policy withheld a class for this example.' :
                'The calibrated score fell outside the saved uncertainty margin.'}</p>
            </div>
          </div>}
          {result && !guestOnly && <SaveDemoAssessment receipt={result.receipt} csrfToken={csrfToken} />}
          {result && result.state !== 'abstained' && <PredictionExplanation explanation={result.local_explanation} calibrated />}
          <details className="feature-details">
            <summary>View fictional input values</summary>
            <dl className="review-list">{example.fields.map(field => <div key={field.label}>
              <dt>{field.label}</dt><dd>{field.value ?? 'Unknown'}</dd>
            </div>)}</dl>
            <p className="muted">Omitted fields are unknown and use the pipeline’s saved preprocessing.</p>
          </details>
          <p className="muted">Fictional examples only. This research demo cannot confirm or rule out PMOS.</p>
          {catalog.data.policy_version && <p className="policy-meta">Policy <code>{catalog.data.policy_version}</code></p>}
        </>}
      </section>
      <section className="panel policy-study">
        {catalog.data ? <CoverageSummary target={catalog.data.target_coverage} /> : <ActionLink to="research/reliability">Explore the aggregate study</ActionLink>}
      </section>
    </div>
    <ActionLink to="assessment">Original assessment</ActionLink>
  </>;
}
