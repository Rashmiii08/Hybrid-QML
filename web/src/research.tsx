import { useState } from 'react';
import {
  Bar, BarChart, CartesianGrid, Cell, ErrorBar, Legend, ReferenceLine, Scatter, ScatterChart, Tooltip, XAxis, YAxis,
} from 'recharts';
import { type Circuit, type Dataset, type Importance, type Model, type Pair, type Qamo, type Repeated, mean, metrics, pct, scenarioName, useApi } from './api';
import { ReliabilityResearch } from "./reliability";
import { Chart } from "./chart";
import { Loading, Metric, ModelSelect, Notice, Title } from './ui';

import { WorkbookScores, fullWorkbookMethods } from "./findings";
import { ClassicalOptimization } from "./classical";

const TEAL = '#087f76';
const PURPLE = '#7150c5';
const percentAxis = (n: number) => Math.round(n * 100) + '%';
const grid = <CartesianGrid stroke="#dbe5eb" vertical={false} />;

export function Comparison() {
  const pairs = useApi<Pair[]>('comparisons');
  const [budget, setBudget] = useState(2);
  const [size, setSize] = useState(160);
  const [metric, setMetric] = useState('balanced_accuracy');
  const sizes = [...new Set((pairs.data ?? []).filter(p => p.budget === budget).map(p => p.train_count))];
  const activeSize = sizes.includes(size) ? size : sizes[0];
  const pair = pairs.data?.find(p => p.budget === budget && p.train_count === activeSize);
  const timed = metric === 'fit' || metric === 'predict';
  const chartRows = pair?.models.map(m => ({ name: m.name, value: metric === 'fit' ? m.fit_seconds :
    metric === 'predict' ? m.prediction_seconds : m.metrics[metric] })) ?? [];
  return <>
    <Title title="Classical vs. quantum AI" description="Compare kernel models using the same symptom features and evaluation records." />
    <div className="two-columns">
      <section className="panel"><h2>Classical machine learning</h2><p>Logistic regression combines weighted inputs. Random forest votes across trees. The matched SVM uses an RBF similarity function.</p></section>
      <section className="panel quantum-panel"><h2>Quantum machine learning</h2><p>QSVC encodes inputs using a ZZ circuit. Qiskit simulates state overlap to build a similarity matrix used by a classical SVM.</p></section>
    </div>
    <section className="panel">
      <h2>Matched symptom experiments</h2>
      <p>The learning-curve study reused the original evaluation partition and is exploratory. Diagnostic-assisted benchmarks appear separately in Research.</p>
      {pairs.loading && <Loading />}
      {pairs.error && <Notice retry={pairs.retry}>{pairs.error}</Notice>}
      {pairs.data && <>
        <div className="filters">
          <label className="field"><span>Feature budget</span><select value={budget} onChange={e => setBudget(Number(e.target.value))}>
            {[...new Set(pairs.data.map(p => p.budget))].map(n => <option key={n} value={n}>{n} features</option>)}</select></label>
          <label className="field"><span>Training records</span><select value={activeSize} onChange={e => setSize(Number(e.target.value))}>
            {sizes.map(n => <option key={n}>{n}</option>)}</select></label>
          <label className="field"><span>Comparison metric</span><select value={metric} onChange={e => setMetric(e.target.value)}>
            {Object.entries({ ...metrics, fit: 'Fit time (s)', predict: 'Prediction time (s)' }).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select></label>
        </div>
        {pair ? <>
          <p className="muted">Shared partition: {pair.train_count} training and {pair.test_count} evaluation records. Shared features: {pair.features.join(', ')}.</p>
          <Chart label="Matched RBF SVM and quantum QSVC results"><BarChart data={chartRows} margin={{ left: 2, right: 16 }}>
            {grid}<XAxis dataKey="name" /><YAxis domain={timed ? [0, 'auto'] : [0, 1]} tickFormatter={timed ? undefined : percentAxis} />
            <Tooltip formatter={(n: number) => timed ? n.toFixed(4) + ' s' : pct(n)} />
            <Bar isAnimationActive={false} dataKey="value" name={timed ? 'Time' : 'Score'} radius={[6, 6, 0, 0]} maxBarSize={86}>
              {chartRows.map(row => <Cell key={row.name} fill={row.name === 'QSVC' ? PURPLE : TEAL} />)}
            </Bar>
          </BarChart></Chart>
          <Table headings={['Model', 'Balanced accuracy', 'Sensitivity', 'Specificity', 'F1', 'Features', 'Qubits', 'Fit (s)', 'Prediction (s)']}
            rows={pair.models.map(m => [m.name, pct(m.metrics.balanced_accuracy), pct(m.metrics.sensitivity), pct(m.metrics.specificity),
              m.metrics.f1.toFixed(3), pair.budget, m.circuit ? pair.budget : '—', m.fit_seconds.toFixed(4), m.prediction_seconds.toFixed(4)])} />
        </> : <Notice>No saved comparison matches these filters.</Notice>}
      </>}
    </section>
  </>;
}

export function CircuitExplorer({ models }: { models: Model[] }) {
  const quantum = models.filter(m => m.available && m.qubits);
  const [id, setId] = useState('');
  const [budget, setBudget] = useState(3);
  const [gate, setGate] = useState<{ path: string; index: number } | null>(null);
  const path = id ? 'models/' + encodeURIComponent(id) + '/circuit' : 'circuits/study/' + budget;
  const circuit = useApi<Circuit>(path);
  const selected = circuit.data?.gates[gate?.path === path ? gate.index : 0];
  const layers = new Map<number, { index: number; gate: Circuit['gates'][number] }[]>();
  const next = new Map<number, number>();
  circuit.data?.gates.forEach((instruction, index) => {
    const occupied = Array.from({ length: Math.max(...instruction.wires) - Math.min(...instruction.wires) + 1 },
      (_, i) => i + Math.min(...instruction.wires));
    const column = Math.max(...occupied.map(w => next.get(w) ?? 0));
    occupied.forEach(w => next.set(w, column + 1));
    layers.set(column, [...(layers.get(column) ?? []), { index, gate: instruction }]);
  });
  return <>
    <Title title="Quantum circuit explorer" description="Inspect the actual Qiskit feature map and explore how inputs become a kernel." />
    <section className="panel">
      <div className="filters">
        <label className="field"><span>Circuit source</span><select value={id} onChange={e => setId(e.target.value)}>
          <option value="">QAMO-FS study</option>
          {quantum.map(m => <option value={m.id} key={m.id}>{scenarioName[m.scenario]} · {m.qubits} qubits · {m.cohort}</option>)}
        </select></label>
        {!id && <label className="field"><span>Feature budget</span><select value={budget} onChange={e => setBudget(Number(e.target.value))}>
          {[2, 3, 4].map(n => <option value={n} key={n}>{n} qubits</option>)}</select></label>}
      </div>
      {circuit.loading && <Loading />}
      {circuit.error && <Notice retry={circuit.retry}>{circuit.error}</Notice>}
      {circuit.data && <>
        <p className="muted">{circuit.data.qubits} qubits · depth {circuit.data.depth} · ZZ · {circuit.data.configuration.repetitions} repetitions · {circuit.data.configuration.entanglement} entanglement</p>
        <p className="circuit-instructions">{id ? 'Loaded from a saved model bundle.' : 'Reconstructed from the recorded study configuration.'} Scroll inside the diagram and select a gate to inspect it.</p>
        <div className="circuit-scroll" role="region" tabIndex={0} aria-label="Qiskit circuit diagram">
          <div className="circuit" style={{ gridTemplateColumns: `52px repeat(${layers.size}, 56px)`, gridTemplateRows: `repeat(${circuit.data.qubits}, 55px)` }}>
            {circuit.data.features.map((feature, i) => <div className="circuit-wire" key={feature} style={{ gridRow: i + 1, gridColumn: '1 / -1' }} title={feature}>q{i}</div>)}
            {[...layers].flatMap(([column, entries]) => entries.map(({ index, gate: item }) =>
              <div className={'circuit-slot ' + (item.wires.length > 1 ? 'controlled' : '')} key={index}
                style={{ gridColumn: column + 2, gridRow: `${Math.min(...item.wires) + 1} / ${Math.max(...item.wires) + 2}` }}>
                {item.name === 'cx' && <span aria-hidden="true" className={'control-dot ' + (item.wires[0] < item.wires[1] ? 'top-wire' : 'bottom-wire')} />}
                <button className={'gate ' + (selected === item ? 'selected' : '') + (item.name === 'cx'
                  ? ' target-gate ' + (item.wires[0] < item.wires[1] ? 'bottom-wire' : 'top-wire') : '')}
                  onClick={() => setGate({ path, index })}
                  aria-label={`Gate ${index + 1}: ${item.name.toUpperCase()} on ${item.wires.map(w => 'q' + w).join(', ')}`}
                  aria-pressed={selected === item}>{item.name === 'cx' ? '⊕' : item.name.toUpperCase()}</button>
              </div>,
            ))}
          </div>
        </div>
        <ul className="wire-legend">{circuit.data.features.map((feature, i) => <li key={feature}><code>q{i}</code> {feature}</li>)}</ul>
        {selected && <div className="gate-detail" aria-live="polite"><strong>{selected.name.toUpperCase()}</strong> · {selected.wires.map(w => 'q' + w).join(', ')}
          <p>{({ h: 'Creates a superposition from the initial basis state.', p: 'Adds an input-dependent phase that encodes one feature or a pair of features.', cx: 'Applies a controlled operation between two qubits. The dot marks the control and ⊕ marks the target.' } as Record<string, string>)[selected.name] ?? 'Operation from the saved feature map.'}</p>
          {selected.parameters.length > 0 && <code>{selected.parameters.join(', ')}</code>}
        </div>}
      </>}
    </section>
    <div className="two-columns">
      <section className="panel"><h2>From features to states</h2><p>Saved preprocessing scales the selected values before the ZZ map encodes them as phases. One input corresponds to one qubit, a simulated unit of quantum information. Entangling operations let the map represent interactions between inputs.</p></section>
      <section className="panel"><h2>From states to predictions</h2><p>Squared state overlap measures similarity. The classical SVM uses those similarities to separate classes. The circuit is simulated locally, and switching views does not train a model.</p></section>
    </div>
  </>;
}

export function Explainability({ models }: { models: Model[] }) {
  const [chosen, setChosen] = useState('');
  const id = chosen || models[0]?.id;
  const selectedModel = models.find(model => model.id === id);
  const importance = useApi<{ importance: Importance[] }>(id ? 'models/' + encodeURIComponent(id) + '/explainability' : null);
  const values = [...(importance.data?.importance ?? [])].sort((a, b) => b.mean - a.mean).slice(0, 12);
  return <>
    <Title title="Explainable AI" description="Understand which inputs mattered across the selected model’s evaluation records." />
    <section className="panel">
      {id ? <ModelSelect models={models} value={id} onChange={setChosen} /> : <Notice>Restore the saved benchmark report to view explanations.</Notice>}
      {selectedModel && <details className="feature-details">
        <summary>{selectedModel.features.length} selected input fields</summary>
        <p className="muted">These are the fields used by this saved experiment. Names follow the workbook schema.</p>
        <ul className="simple-list">{selectedModel.features.map(feature => <li key={feature}>{feature}</li>)}</ul>
      </details>}
      {importance.loading && <Loading />}
      {importance.error && <Notice retry={importance.retry}>{importance.error}</Notice>}
      {values.length > 0 && <>
        <h2>Global permutation importance</h2><p>Each score measures the change in balanced accuracy when a feature is shuffled.</p>
        <Chart label="Top feature importances with standard deviation"><BarChart data={values}>
          {grid}<XAxis dataKey="feature" hide /><YAxis tickFormatter={percentAxis} />
          <Tooltip formatter={(n: number) => pct(n)} /><ReferenceLine y={0} stroke="#73849e" />
          <Bar isAnimationActive={false} dataKey="mean" name="Mean change" fill={TEAL} radius={[4, 4, 0, 0]}><ErrorBar dataKey="std" width={4} stroke="#374864" /></Bar>
        </BarChart></Chart>
        <Table headings={['Feature', 'Mean change', 'Standard deviation']} rows={values.map(v => [v.feature, pct(v.mean), pct(v.std)])} />
      </>}
    </section>
    <Notice>Global importance describes the model across a dataset. It cannot explain a single classification or establish a medical cause.</Notice>
  </>;
}

type CellValue = string | number;
function Table({ headings, rows }: { headings: string[]; rows: CellValue[][] }) {
  return <div className="table-wrap" tabIndex={0}><table><thead><tr>{headings.map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
    <tbody>{rows.map((row, i) => <tr key={i}>{row.map((value, j) => <td key={j}>{value}</td>)}</tr>)}</tbody></table></div>;
}

function Benchmarks({ models, quantum }: { models: Model[]; quantum: boolean }) {
  const [scenario, setScenario] = useState('symptoms');
  const [id, setId] = useState('');
  const rows = models.filter(m => (quantum ? m.model === 'QSVC' : m.cohort === 'classical') && m.scenario === scenario);
  const selected = rows.find(m => m.id === id) ?? rows[0];
  return <>
    <label className="field"><span>Scenario</span><select value={scenario} onChange={e => setScenario(e.target.value)}>
      {Object.entries(scenarioName).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
    </select></label>
    <p className="muted">{quantum ? 'Saved QSVC holdout experiments use the matched subset.' :
      'Classical holdout benchmarks use the larger split. Diagnostic inputs can overlap with labeling criteria.'}</p>
    {rows.length ? <>
      <Table headings={['Model', 'Features', 'Train', 'Test', 'Accuracy', 'Balanced accuracy', 'Sensitivity', 'Specificity', 'F1']}
        rows={rows.map(m => [m.model, m.features.length, m.train_count, m.test_count, pct(m.metrics.accuracy),
          pct(m.metrics.balanced_accuracy), pct(m.metrics.sensitivity), pct(m.metrics.specificity), m.metrics.f1.toFixed(3)])} />
      {selected && <><ModelSelect models={rows} value={selected.id} onChange={setId} label="Confusion matrix experiment" />
        <Table headings={['Observed / predicted', 'PCOS-negative', 'PCOS-positive']} rows={selected.confusion_matrix.map((r, i) =>
          [i === 0 ? 'PCOS-negative' : 'PCOS-positive', ...r])} /></>}
    </> : <Notice>No saved results in this scenario.</Notice>}
  </>;
}

function DatasetPanel() {
  const data = useApi<Dataset>('dataset');
  const [kind, setKind] = useState('missing');
  const [feature, setFeature] = useState('');
  if (data.loading) return <Loading />;
  if (!data.data) return <Notice retry={data.retry}>{data.error}</Notice>;
  const value = data.data;
  const selected = feature || Object.keys(value.correlations)[0];
  const rows = kind === 'correlation' ? Object.entries(value.correlations[selected] ?? {}).map(([k, v]) => [k, v ?? '—']) :
    Object.entries(kind === 'missing' ? value.missing : value.outliers);
  return <>
    <div className="metrics-grid"><Metric label="Records" value={value.records} /><Metric label="Positive labels" value={value.classes['1']} />
      <Metric label="Negative labels" value={value.classes['0']} /><Metric label="Excluded duplicates" value={value.duplicates} /></div>
    <p className="muted">Aggregate audit from worksheet {value.sheet}. Identifiers and individual records stay outside the interface.</p>
    <div className="filters">
      <label className="field"><span>Dataset audit</span><select value={kind} onChange={e => setKind(e.target.value)}>
        <option value="missing">Missing values</option><option value="outliers">IQR outlier counts</option><option value="correlation">Feature correlations</option>
      </select></label>
      {kind === 'correlation' && <label className="field"><span>Reference feature</span><select value={selected} onChange={e => setFeature(e.target.value)}>
        {Object.keys(value.correlations).map(key => <option key={key}>{key}</option>)}
      </select></label>}
    </div>
    <Table headings={['Feature', kind === 'correlation' ? 'Pearson correlation' : 'Records']} rows={rows} />
  </>;
}

function QamoPanel({ data }: { data: Qamo }) {
  const [fold, setFold] = useState(data.frontiers[0].fold);
  const [budget, setBudget] = useState(4);
  const rows = data.results.filter(r => r.model === 'QSVC' && r.budget === budget && !r.method.includes('adaptive budget'));
  const means = [...new Set(rows.map(r => r.method))].map(method => {
    const group = rows.filter(r => r.method === method);
    const ba = mean(group.map(r => r.metrics.balanced_accuracy));
    const sd = Math.sqrt(group.reduce((sum, r) => sum + (r.metrics.balanced_accuracy - ba) ** 2, 0) / Math.max(1, group.length - 1));
    return [method, pct(ba), pct(sd), pct(mean(group.map(r => r.metrics.sensitivity))), pct(mean(group.map(r => r.metrics.specificity)))];
  });
  return <>
    <p>QAMO-FS weighs validation performance, sensitivity, feature stability and estimated cost before selecting a feature and circuit setting.</p>
    <div className="filters">
      <label className="field"><span>QSVC feature budget</span><select value={budget} onChange={e => setBudget(Number(e.target.value))}>
        {[...new Set(data.results.map(r => r.budget))].sort().map(n => <option key={n}>{n}</option>)}</select></label>
      <label className="field"><span>Pareto outer fold</span><select value={fold} onChange={e => setFold(Number(e.target.value))}>
        {data.frontiers.map(f => <option key={f.fold}>{f.fold}</option>)}</select></label>
    </div>
    <Table headings={['Method', 'Balanced accuracy', 'Fold SD', 'Sensitivity', 'Specificity']} rows={means} />
    <h3>Pareto frontier projection</h3>
    <Chart label="Inner validation accuracy versus estimated work"><ScatterChart margin={{ right: 15 }}>
      <XAxis dataKey="work" type="number" name="Work proxy" tickFormatter={n => (n / 1e6).toFixed(1) + 'M'} />
      <YAxis dataKey="balanced_accuracy" type="number" name="Balanced accuracy" tickFormatter={percentAxis} domain={[0, 1]} />
      <Tooltip cursor={{ strokeDasharray: '3 3' }} /><Scatter isAnimationActive={false} fill={PURPLE} data={data.frontiers.find(f => f.fold === fold)?.candidates} />
    </ScatterChart></Chart>
    <p className="muted">The frontier uses training-only validation. The horizontal axis is a work proxy, not hardware time.</p>
  </>;
}

const tabs = ['Dataset overview', 'Classical ML', 'Classical optimization', 'Quantum ML', 'Feature selection', 'QAMO-FS analysis', 'Computational efficiency', 'Reliability', 'Limitations'] as const;
export function Research({ models, initialTab }: { models: Model[]; initialTab?: string }) {
  const [tab, setTab] = useState<(typeof tabs)[number]>(
    tabs.find(name => name === initialTab) ?? 'Dataset overview',
  );
  const qamo = useApi<Qamo>(tab === 'Feature selection' ? 'research/qamo' : null);
  const repeated = useApi<Repeated>(tab === 'QAMO-FS analysis' || tab === 'Computational efficiency' ? 'research/repeated' : null);
  return <>
    <Title title="Research & model insights" description="Review dataset evidence, saved results, and the limits of each experiment." />
    <div className="tabs" role="group" aria-label="Research views">
      {tabs.map(name => <button key={name} aria-pressed={tab === name} onClick={() => setTab(name)}>{name}</button>)}
    </div>
    <section className="panel"><h2>{tab}</h2>
      {tab === 'Reliability' && <ReliabilityResearch />}
      {tab === 'Dataset overview' && <DatasetPanel />}
      {tab === 'Classical optimization' && <ClassicalOptimization />}
      {tab === 'Classical ML' && <Benchmarks models={models} quantum={false} />}
      {tab === 'Quantum ML' && <Benchmarks models={models} quantum />}
      {tab === 'Feature selection' && (qamo.loading ? <Loading /> : qamo.data ?
        <QamoPanel data={qamo.data} /> : qamo.error && <Notice retry={qamo.retry}>{qamo.error}</Notice>)}
      {repeated.loading && <Loading />}
      {repeated.error && <Notice retry={repeated.retry}>{repeated.error}</Notice>}
      {tab === 'QAMO-FS analysis' && repeated.data && <>
        <WorkbookScores data={repeated.data} />
        <p>The paired gain was small and varied by fold. Four-feature ANOVA QSVC had the highest mean among these three methods.</p>
        <Table headings={['Outer fold', 'Original adaptive', 'Repeated-inner', 'ANOVA, four features', 'Difference (pp)']}
          rows={repeated.data.folds.map(f => [f.fold, ...fullWorkbookMethods.map(m => {
            const row = f.results.find(r => r.method === m.match && (!m.budget || r.budget === m.budget));
            return row ? pct(row.metrics.balanced_accuracy) : '—';
          }), (f.difference * 100).toFixed(2)])} />
      </>}
      {tab === 'Computational efficiency' && repeated.data && <>
        <p>Original and repeated searches share outer folds. Repeated search includes the ANOVA candidates. These timings measure local simulation.</p>
        <Chart label="Per-fold search time in seconds"><BarChart data={repeated.data.folds}>
          {grid}<XAxis dataKey="fold" /><YAxis /><Tooltip /><Legend />
          <Bar isAnimationActive={false} dataKey="original_seconds" name="Original search" fill={TEAL} />
          <Bar isAnimationActive={false} dataKey="repeated_seconds" name="Repeated search" fill={PURPLE} />
        </BarChart></Chart>
        <Table headings={['Outer fold', 'Original (s)', 'Repeated (s)']} rows={repeated.data.folds.map(f =>
          [f.fold, f.original_seconds.toFixed(1), f.repeated_seconds.toFixed(1)])} />
      </>}
      {tab === 'Limitations' && <ul className="simple-list">
        <li>Retrospective labels from a single previously studied workbook do not establish independent validation or prospective screening utility.</li>
        <li>Diagnostic-assisted features overlap with clinical criteria and answer a different question from symptom-only features.</li>
        <li>Global feature importance describes how a model behaves. It does not establish medical causation.</li>
        <li>Statevector timings measure classical simulation. No physical hardware acceleration was measured.</li>
        <li>Future work requires an external cohort, calibration and prospective evaluation before clinical use could be considered.</li>
      </ul>}
    </section>
  </>;
}
