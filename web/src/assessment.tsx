import { useEffect, useId, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, FlaskConical, LoaderCircle, RotateCcw } from 'lucide-react';
import { type Feature, type Importance, type Model, type Result, metrics, pct, request, scenarioName, useApi } from './api';
import { Loading, Metric, ModelSelect, Notice, Title } from './ui';
import './assessment.css';

type Values = Record<string, number | null>;
export type SavedResult = { model: Model; fields: Feature[]; values: Values; output: Result };
const basics = new Set(['Age (yrs)', 'Weight (Kg)', 'Height(Cm)', 'BMI']);
const steps = ['Basic information', 'Symptoms & measurements', 'Review inputs', 'Run analysis', 'Results'];

function display(field: Feature, value: number | null | undefined) {
  return value == null ? 'Unknown' : field.choices[value] ?? String(value);
}

function InputField({ field, value, update }: {
  field: Feature; value: number | null | undefined; update: (value: number | null) => void;
}) {
  const hint = useId();
  const choices = Object.entries(field.choices);
  if (field.kind === 'category' && choices.length === 2) {
    return <fieldset className="response-options">
      <legend>{field.label}</legend>
      <div>{[...choices, ['', 'Unknown']].map(([key, label]) =>
        <label key={key}>
          <input type="radio" name={field.name} value={key} checked={String(value ?? '') === key}
            onChange={() => update(key === '' ? null : Number(key))} />
          <span>{label}</span>
        </label>)}
      </div>
    </fieldset>;
  }
  if (field.kind === 'category') {
    return <label className="field"><span>{field.label}</span>
      <select value={value ?? ''} onChange={event => update(event.target.value === '' ? null : Number(event.target.value))}>
        <option value="">Unknown</option>
        {choices.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select>
    </label>;
  }
  const range = field.observed_range;
  const outside = value != null && range && (value < range[0] || value > range[1]);
  return <label className="field">
    <span>{field.label}</span>
    <input type="number" min={0} step="any" inputMode="decimal" placeholder="Unknown" value={value ?? ''}
      aria-label={field.label} aria-describedby={hint}
      onChange={event => update(event.target.value === '' ? null : event.target.valueAsNumber)} />
    <small id={hint} aria-live="polite">
      <span className="measurement-error">Enter zero or a positive number, or leave this blank.</span>
      {range && <span className="measurement-range">
        {outside && <strong>Outside range. </strong>}Observed in training · {range.map(n => Number(n.toFixed(2))).join('–')}
      </span>}
    </small>
  </label>;
}

function InputSummary({ fields, values }: { fields: Feature[]; values: Values }) {
  return <dl className="review-list">{fields.map(field =>
    <div key={field.name}><dt>{field.label}</dt>
      <dd className={values[field.name] == null ? 'omitted' : undefined}>{display(field, values[field.name])}</dd>
    </div>)}</dl>;
}

export function Assessment({ models, draft, onResult }: { models: Model[]; draft: SavedResult | null; onResult: (result: SavedResult) => void }) {
  const initial = models.find(m => m.available && m.scenario === 'symptoms' && m.model === 'Logistic Regression') ?? models[0];
  const [id, setId] = useState(draft?.model.id ?? initial?.id ?? '');
  const [values, setValues] = useState<Values>(draft?.values ?? {});
  const [step, setStep] = useState(draft ? 2 : 0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const active = useRef<AbortController | null>(null);
  const form = useRef<HTMLFieldSetElement>(null);
  const stepHeading = useRef<HTMLHeadingElement>(null);
  const moveFocus = useRef(false);
  useEffect(() => () => active.current?.abort(), []);
  useEffect(() => {
    if (moveFocus.current && stepHeading.current) {
      stepHeading.current.focus();
      moveFocus.current = false;
    }
  }, [step]);
  const goToStep = (next: number) => {
    moveFocus.current = next !== step;
    setStep(next);
    setError('');
  };
  const model = models.find(m => m.id === id);
  const fields = useApi<Feature[]>(model?.available ? 'models/' + encodeURIComponent(id) + '/features' : null);
  const current = fields.data?.filter(f => step === 0 ? basics.has(f.name) : !basics.has(f.name)) ?? [];
  const filled = Object.values(values).filter(v => v != null).length;
  const reset = () => { setValues({}); setStep(0); setError(''); };
  async function analyze() {
    if (!model || !fields.data || !filled || active.current) return;
    const inputs = Object.fromEntries(fields.data.map(field => [field.name, values[field.name] ?? null]));
    setBusy(true); setError('');
    const controller = new AbortController();
    active.current = controller;
    try {
      const output = await request<Result>('models/' + encodeURIComponent(id) + '/predict', {
        method: 'POST', signal: controller.signal, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ inputs }),
      });
      onResult({ model, fields: fields.data, values: inputs, output });
    } catch (err) {
      if (!controller.signal.aborted) setError((err as Error).message);
    } finally { active.current = null; if (!controller.signal.aborted) setBusy(false); }
  }
  return <>
    <Title title="PMOS assessment" description="Use a model trained on historical PCOS labels. Enter fictional values only." />
    <div className="assessment-layout">
      <aside className="panel step-panel" aria-label="Assessment progress"><ol>
        {steps.map((name, i) => <li className={'step ' + (step === i ? 'active' : i < step ? 'complete' : '')} key={name} aria-current={step === i ? 'step' : undefined}>
          <span>{i < step ? <Check size={16} aria-label="Completed" /> : i + 1}</span><strong>{name}</strong>
        </li>)}</ol>
        <p>The result is an experimental classification. It cannot confirm or exclude a diagnosis.</p>
      </aside>
      <section className="panel assessment-form">
        {models.length === 0 ? <Notice>No saved models available. Restore the benchmark report and model files.</Notice> :
          <fieldset ref={form} disabled={busy} aria-busy={busy}>
            <ModelSelect models={models} value={id} onChange={v => { setId(v); reset(); }} />
            {model && <p className="model-context">{scenarioName[model.scenario]} · {model.features.length} inputs · {model.train_count} training and {model.test_count} test records</p>}
            <div className="inline-actions">
              {model?.scenario === 'symptoms' && <button className="button secondary small" disabled={!fields.data}
                onClick={() => { setValues(Object.fromEntries((fields.data ?? []).map(f => [f.name, f.example]))); goToStep(2); }}>
                <FlaskConical size={16} /> Try a fictional example
              </button>}
              <button className="button ghost small" onClick={reset}><RotateCcw size={15} /> Reset</button>
            </div>
            {!model?.available && <Notice>The selected model file is missing. Choose another saved model or restore it.</Notice>}
            {fields.loading && <Loading />}
            {fields.error && <Notice retry={fields.retry}>{fields.error}</Notice>}
            {fields.data && <div className="assessment-step" key={step}>
              <div className="step-heading"><p className="eyebrow">STEP {step + 1} OF {steps.length}</p>
                <h2 ref={stepHeading} tabIndex={-1}>{steps[step]}</h2>
                {step < 2 && current.length > 0 && <p>Leave unknown values blank. The saved model fills them using its training data.</p>}
                {step >= 2 && <p>{filled} of {fields.data.length} inputs provided. The model fills any unknowns using its training data.</p>}
              </div>
              {step <= 1 && <div className="form-grid">
                {!current.length && <p>This model has no inputs in this step. Continue to the next step.</p>}
                {current.map(field => <InputField key={field.name} field={field} value={values[field.name]}
                  update={value => setValues(v => ({ ...v, [field.name]: value }))} />)}
              </div>}
              {step === 2 && <InputSummary fields={fields.data} values={values} />}
              {step === 3 && <p>Apply saved preprocessing and evaluate this fictional example with <strong>{model?.model}</strong>.</p>}
              {busy && <p className="loading" role="status"><LoaderCircle size={17} /> Running the saved model…</p>}
              {error && <Notice>{error}</Notice>}
              <div className="form-actions">
                {step > 0 && <button className="button secondary" onClick={() => goToStep(step - 1)}><ArrowLeft size={16} /> Previous</button>}
                {step < 3 ? <button className="button primary" onClick={() => {
                  const invalid = form.current?.querySelector<HTMLInputElement>('input:invalid');
                  if (invalid) return invalid.focus();
                  if (step === 2 && !filled) return setError('Enter at least one fictional value before running the model. Choose Previous to edit inputs.');
                  goToStep(step + 1);
                }}>Next <ArrowRight size={16} /></button> :
                  <button className="button primary" onClick={analyze}>Run analysis <ArrowRight size={16} /></button>}
              </div>
            </div>}
          </fieldset>}
      </section>
    </div>
  </>;
}

export function AssessmentResult({ result }: { result: SavedResult | null }) {
  const explanation = useApi<{ importance: Importance[] }>(result ? 'models/' + encodeURIComponent(result.model.id) + '/explainability' : null);
  const influential = explanation.data?.importance.filter(x => x.mean > 0).sort((a, b) => b.mean - a.mean).slice(0, 3);
  if (!result) return <><Title title="Assessment results" description="The output of the last fictional example in this session." />
    <Notice>Run a fictional assessment to see its result.</Notice><a className="button primary" href="#assessment">Start assessment</a></>;
  return <>
    <Title title="Assessment results" description="Step 5 of 5 · Saved-model output for a fictional example." />
    <section className="panel result-banner prediction"><FlaskConical size={28} /><div>
      <p className="muted">Experimental classification · historical PCOS label</p><h2>{result.output.experimental_class}</h2>
      <p>{result.model.model} · {scenarioName[result.model.scenario]} · {result.model.features.length} inputs</p>
    </div></section>
    <Notice>The output cannot confirm or rule out PMOS. The saved model uses historical PCOS labels and has no validated clinical use.</Notice>
    {result.output.outside_observed_range.length > 0 && <Notice>Outside the saved training range: {result.output.outside_observed_range.map(name => result.fields.find(f => f.name === name)?.label ?? name).join(', ')}.</Notice>}
    <div className="hero-actions results-actions">
      <a className="button primary" href="#assessment/review"><ArrowLeft size={16} /> Return to assessment</a>
      <button className="button secondary" onClick={() => document.getElementById('fictional-review')?.focus()}>Review fictional inputs</button>
      <a className="button secondary" href="#assessment">Try another example</a>
    </div>
    <h2>Model-level evaluation</h2>
    <div className="metrics-grid">{(['balanced_accuracy', 'sensitivity', 'specificity', 'f1'] as const).map(key =>
      <Metric key={key} label={metrics[key]} value={key === 'f1' ? result.model.metrics[key].toFixed(3) : pct(result.model.metrics[key])} />)}</div>
    <p className="muted">This experiment used {result.model.train_count} training and {result.model.test_count} test records. Scores summarize the test set.</p>
    <div className="two-columns results-details">
      <section className="panel" id="fictional-review" tabIndex={-1}><h2>Fictional inputs</h2>
        {!!result.output.imputed_fields.length && <p>The saved model filled {result.output.imputed_fields.length} unknown {result.output.imputed_fields.length === 1 ? 'value' : 'values'}.</p>}
        <InputSummary fields={result.fields} values={result.values} />
      </section>
      <section className="panel"><h2>Model-wide influential features</h2>
        {explanation.loading && <Loading />}
        {explanation.error && <Notice retry={explanation.retry}>{explanation.error}</Notice>}
        {influential && (influential.length ? <>
          <p>Largest mean drops in balanced accuracy when a feature was shuffled, in percentage points.</p>
          <ul className="impact-list">{influential.map(item => <li key={item.feature}>
            <span>{item.feature}</span><strong>{(item.mean * 100).toFixed(2)} pp</strong>
            <div aria-hidden="true"><span style={{ width: `${item.mean / influential[0].mean * 100}%` }} /></div>
          </li>)}</ul>
        </> : <p>Shuffling individual features produced no mean drop in balanced accuracy.</p>)}
        <p>Permutation importance describes patterns across evaluation records. It cannot explain this individual output.</p>
        <div className="inline-actions">
          <a className="text-link" href="#comparison">Compare with QSVC <ArrowRight size={15} /></a>
          <a className="text-link" href="#about">Research methodology <ArrowRight size={15} /></a>
        </div>
      </section>
    </div>
  </>;
}
