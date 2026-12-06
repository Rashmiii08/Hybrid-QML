import { useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, FlaskConical, RotateCcw } from 'lucide-react';
import { type Feature, type Importance, type Model, type Result, metrics, pct, request, scenarioName, useApi } from './api';
import { Loading, Metric, ModelSelect, Notice, Title } from './ui';

type Values = Record<string, number | null>;
export type SavedResult = { model: Model; fields: Feature[]; values: Values; output: Result };
const basics = new Set(['Age (yrs)', 'Weight (Kg)', 'Height(Cm)', 'BMI']);
const steps = ['Basic information', 'Symptoms & measurements', 'Review inputs', 'Run analysis', 'Results'];

function display(field: Feature, value: number | null | undefined) {
  return value == null ? 'Unknown' : field.choices[value] ?? String(value);
}

export function Assessment({ models, onResult }: { models: Model[]; onResult: (result: SavedResult) => void }) {
  const initial = models.find(m => m.available && m.scenario === 'symptoms' && m.model === 'Logistic Regression') ?? models[0];
  const [id, setId] = useState(initial?.id ?? '');
  const [values, setValues] = useState<Values>({});
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const active = useRef(false);
  const model = models.find(m => m.id === id);
  const fields = useApi<Feature[]>(model?.available ? 'models/' + encodeURIComponent(id) + '/features' : null);
  const current = fields.data?.filter(f => step === 0 ? basics.has(f.name) : !basics.has(f.name)) ?? [];
  const hasValue = Object.values(values).some(v => v != null);
  const reset = () => { setValues({}); setStep(0); setError(''); };
  async function analyze() {
    if (!model || !fields.data || !hasValue || active.current) return;
    const inputs = Object.fromEntries(fields.data.map(field => [field.name, values[field.name] ?? null]));
    setBusy(true); setError(''); active.current = true;
    try {
      const output = await request<Result>('models/' + encodeURIComponent(id) + '/predict', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ inputs }),
      });
      onResult({ model, fields: fields.data, values: inputs, output });
    } catch (err) {
      setError((err as Error).message);
    } finally { active.current = false; setBusy(false); }
  }
  return <>
    <Title title="PCOS assessment" description="Walk through a fictional example with a saved research model." />
    <div className="assessment-layout">
      <aside className="panel step-panel" aria-label="Assessment progress">
        {steps.map((name, i) => <div className={'step ' + (step === i ? 'active' : '')} key={name} aria-current={step === i ? 'step' : undefined}>
          <span>{i < step ? <Check size={14} /> : i + 1}</span>{name}
        </div>)}
        <p>Research demonstration. Use fictional inputs only.</p>
      </aside>
      <section className="panel assessment-form">
        {models.length === 0 ? <Notice>No saved models available. Restore the benchmark report and model files.</Notice> :
          <fieldset disabled={busy}>
            <ModelSelect models={models} value={id} onChange={v => { setId(v); reset(); }} />
            <div className="inline-actions">
              {model?.scenario === 'symptoms' && <button className="button secondary small" disabled={!fields.data}
                onClick={() => { setValues(Object.fromEntries((fields.data ?? []).map(f => [f.name, f.example]))); setStep(2); setError(''); }}>
                <FlaskConical size={16} /> Try a fictional example
              </button>}
              <button className="button ghost small" onClick={reset}><RotateCcw size={15} /> Reset</button>
            </div>
            {!model?.available && <Notice>The selected model file is missing. Choose another saved model or restore it.</Notice>}
            {fields.loading && <Loading />}
            {fields.error && <Notice retry={fields.retry}>{fields.error}</Notice>}
            {fields.data && <>
              <div className="step-heading"><p className="eyebrow">STEP {step + 1} OF {steps.length}</p><h2>{steps[step]}</h2><p>Unknown fields use the model’s saved imputation.</p></div>
              {step <= 1 && <div className="form-grid">
                {!current.length && <p>This model has no inputs in this step. Continue to the next step.</p>}
                {current.map(f => <label className="field" key={f.name}><span>{f.label}</span>
                  {f.kind === 'category' ? <select value={values[f.name] ?? ''} onChange={event => setValues(v => ({
                    ...v, [f.name]: event.target.value === '' ? null : Number(event.target.value),
                  }))}><option value="">Unknown</option>{Object.entries(f.choices).map(([key, label]) =>
                    <option key={key} value={key}>{label}</option>)}</select> :
                    <input type="number" min={0} step="any" placeholder="Unknown" value={values[f.name] ?? ''}
                      onChange={event => {
                        const value = event.target.value === '' ? null : event.target.valueAsNumber;
                        if (value == null || Number.isFinite(value)) setValues(v => ({ ...v, [f.name]: value }));
                      }} />}
                  {f.observed_range && f.kind === 'number' && <small>Observed in training: {f.observed_range.map(value => Number(value.toFixed(2))).join('–')}</small>}
                </label>)}
              </div>}
              {step === 2 && <dl className="review-list">{fields.data.map(f => <div key={f.name}><dt>{f.label}</dt>
                <dd>{display(f, values[f.name])}</dd></div>)}</dl>}
              {step === 3 && <p>Apply saved preprocessing and evaluate this fictional example with <strong>{model?.model}</strong>.</p>}
              {busy && <p className="loading" role="status">Running the saved model…</p>}
              {error && <Notice>{error}</Notice>}
              <div className="form-actions">
                {step > 0 && <button className="button secondary" onClick={() => { setStep(step - 1); setError(''); }}><ArrowLeft size={16} /> Previous</button>}
                {step < 3 ? <button className="button primary" onClick={() => {
                  if (Object.values(values).some(v => v !== null && v < 0)) return setError('Enter nonnegative measurements or leave those fields blank.');
                  if (step === 2 && !hasValue) return setError('Enter at least one fictional value before running the model.');
                  setError(''); setStep(step + 1);
                }}>Next <ArrowRight size={16} /></button> :
                  <button className="button primary" onClick={analyze}>Run analysis <ArrowRight size={16} /></button>}
              </div>
            </>}
          </fieldset>}
      </section>
    </div>
  </>;
}

export function AssessmentResult({ result }: { result: SavedResult | null }) {
  const explanation = useApi<{ importance: Importance[] }>(result ? 'models/' + encodeURIComponent(result.model.id) + '/explainability' : null);
  if (!result) return <><Title title="Assessment results" description="The output of the last fictional example in this session." />
    <Notice>Run a fictional assessment to see its result.</Notice><a className="button primary" href="#assessment">Start assessment</a></>;
  return <>
    <Title title="Assessment results" description="Step 5 of 5 · Saved-model output for a fictional example." />
    <section className="panel result-banner"><FlaskConical size={24} /><div>
      <p className="muted">Experimental classification</p><h2>{result.output.experimental_class}</h2>
      <p>{result.model.model} · {scenarioName[result.model.scenario]} · {result.model.features.length} inputs</p>
    </div></section>
    <Notice>The output cannot confirm or rule out PCOS. The model was evaluated on historical records and has no validated clinical use.</Notice>
    {result.output.outside_observed_range.length > 0 && <Notice>Outside the saved training range: {result.output.outside_observed_range.map(name => result.fields.find(f => f.name === name)?.label ?? name).join(', ')}.</Notice>}
    <h2>Model-level evaluation</h2>
    <div className="metrics-grid">{(['balanced_accuracy', 'sensitivity', 'specificity', 'f1'] as const).map(key =>
      <Metric key={key} label={metrics[key]} value={key === 'f1' ? result.model.metrics[key].toFixed(3) : pct(result.model.metrics[key])} />)}</div>
    <p className="muted">Held-out results for this experiment, based on {result.model.test_count} records.</p>
    <div className="two-columns">
      <section className="panel" id="fictional-review" tabIndex={-1}><h2>Fictional inputs</h2><dl className="review-list">{result.fields.map(f => <div key={f.name}><dt>{f.label}</dt>
        <dd>{display(f, result.values[f.name])}</dd></div>)}</dl></section>
      <section className="panel"><h2>Model-wide influential features</h2>
        {explanation.loading && <Loading />}
        {explanation.error && <Notice retry={explanation.retry}>{explanation.error}</Notice>}
        {explanation.data && <ul className="simple-list">{[...explanation.data.importance].filter(x => x.mean > 0).sort((a, b) => b.mean - a.mean).slice(0, 3).map(x => <li key={x.feature}>{x.feature}</li>)}</ul>}
        <p>Permutation importance measures which features mattered across evaluation records. It does not explain this individual output.</p>
      </section>
    </div>
    <div className="hero-actions results-actions">
      <a className="button secondary" href="#assessment"><ArrowLeft size={16} /> Return to assessment</a>
      <button className="button secondary" onClick={() => document.getElementById('fictional-review')?.focus()}>Review fictional inputs</button>
      <a className="button secondary" href="#comparison">Compare with QSVC</a>
      <a className="button secondary" href="#about">Research methodology</a>
    </div>
  </>;
}
