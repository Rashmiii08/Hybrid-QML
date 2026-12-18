import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, FlaskConical, LoaderCircle, RotateCcw } from 'lucide-react';
import { type Feature, type Importance, type InputIssue, type Model, type Result, type Validation, InputValidationError, metrics, pct, request, scenarioName, useApi } from './api';
import { Loading, Metric, ModelSelect, Notice, Title } from './ui';
import { InputGrid, InputChecks, type Values } from './validation';
import { historyRequest } from './history-api';
import { PredictionExplanation } from './prediction-explanation';
import { SaveDemoAssessment } from './save-assessment';
import './assessment.css';

export type SavedResult = { model: Model; fields: Feature[]; values: Values; output: Result };
const basics = new Set(['Age (yrs)', 'Weight (Kg)', 'Height(Cm)', 'BMI']);
const steps = ['Basic information', 'Symptoms & measurements', 'Review inputs', 'Run analysis', 'Results'];

function display(field: Feature, value: number | null | undefined) {
  return value == null ? 'Unknown' : field.choices[value] ?? String(value);
}

function postInputs<T>(id: string, action: 'validate' | 'predict', inputs: Values, signal: AbortSignal) {
  return request<T>('models/' + encodeURIComponent(id) + '/' + action, {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(action === 'predict' ? { inputs, explain: true } : { inputs }),
  });
}

function InputSummary({ fields, values }: { fields: Feature[]; values: Values }) {
  return <dl className="review-list">{fields.map(field =>
    <div key={field.name}><dt>{field.label}</dt>
      <dd className={values[field.name] == null ? 'omitted' : undefined}>{display(field, values[field.name])}</dd>
    </div>)}</dl>;
}

export function Assessment({ models, draft, csrfToken, onResult }: {
  models: Model[]; draft: SavedResult | null; csrfToken: string | null; onResult: (result: SavedResult) => void;
}) {
  const initial = models.find(m => m.available && m.scenario === 'symptoms' && m.model === 'Logistic Regression') ?? models[0];
  const [id, setId] = useState(draft?.model.id ?? initial?.id ?? '');
  const [values, setValues] = useState<Values>(draft?.values ?? {});
  const [step, setStep] = useState(draft ? 2 : 0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [validation, setValidation] = useState<Validation | null>(draft?.output.validation ?? null);
  const [resetKey, setResetKey] = useState(0);
  const preview = useRef<AbortController | null>(null);
  const focusBlocked = useRef(false);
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
  const focusIssue = () => {
    const first = form.current?.querySelector<HTMLElement>(
      'input[aria-invalid=true], select[aria-invalid=true], fieldset[aria-invalid=true] input:checked, .input-checks',
    );
    first?.focus();
  };
  useEffect(() => {
    if (!busy && focusBlocked.current) {
      focusIssue();
      focusBlocked.current = false;
    }
  }, [busy, validation]);
  const goToStep = (next: number) => {
    moveFocus.current = next !== step;
    setStep(next);
    setError('');
  };
  const model = models.find(m => m.id === id);
  const fields = useApi<Feature[]>(model?.available ? 'models/' + encodeURIComponent(id) + '/features' : null);
  const current = fields.data?.filter(f => step === 0 ? basics.has(f.name) : !basics.has(f.name)) ?? [];
  const generalIssues = validation && {
    ...validation, issues: validation.issues.filter(issue => issue.blocking && !issue.fields.length),
  };
  const filled = Object.values(values).filter(v => v != null).length;
  const inputs = useMemo(() => fields.data && Object.fromEntries(
    fields.data.map(field => [field.name, values[field.name] ?? null]),
  ), [fields.data, values]);
  const malformed: InputIssue[] = Object.entries(inputs ?? {})
    .filter(([, value]) => value != null && !Number.isFinite(value))
    .map(([name]) => ({
      kind: 'invalid', code: 'number_format', fields: [name], blocking: true, reference: null,
      message: 'Enter a complete finite number or clear this field.',
    }));

  // The debounce is only for inline feedback. Navigation and inference always
  // recheck the exact submitted inputs, independent of any outstanding preview.
  useEffect(() => {
    if (!inputs || !filled || malformed.length) return;
    const controller = new AbortController();
    preview.current = controller;
    const timer = setTimeout(async () => {
      if (controller.signal.aborted || active.current) return;
      try {
        const report = await postInputs<Validation>(id, 'validate', inputs, controller.signal);
        if (!controller.signal.aborted) setValidation(report);
      } catch (err) {
        if (controller.signal.aborted) return;
        if (err instanceof InputValidationError) setValidation(err.validation);
        else setError('Unable to check inputs. Check the API connection and try again.');
      }
    }, 300);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [id, inputs, filled, malformed.length]);

  const update = (name: string, value: number | null) => {
    preview.current?.abort();
    setError('');
    setValues(previous => ({ ...previous, [name]: value }));
    setValidation(previous => previous && ({
      ...previous, issues: previous.issues.filter(issue => !issue.fields.includes(name)),
    }));
  };
  const load = (next: Values, nextStep: number) => {
    preview.current?.abort();
    setValidation(null);
    setResetKey(key => key + 1);
    setValues(next);
    goToStep(nextStep);
  };
  const reset = () => load({}, 0);
  async function advance() {
    if (!model || !fields.data || !inputs || active.current) return;
    if (malformed.length) return focusIssue();
    if (!filled && step < 2) return goToStep(step + 1);
    preview.current?.abort();
    setBusy(true); setError('');
    const controller = new AbortController();
    active.current = controller;
    try {
      const report = await postInputs<Validation>(id, 'validate', inputs, controller.signal);
      if (controller.signal.aborted) return;
      setValidation(report);
      if (!report.can_predict) {
        // Allow returning to the second step to fix a measurement entered there.
        if (step === 0 && report.issues.every(issue =>
          !issue.blocking || (issue.fields.length && issue.fields.every(name => !basics.has(name))),
        )) return goToStep(1);
        focusBlocked.current = true;
        return;
      }
      if (step < 3) return goToStep(step + 1);
      const output = csrfToken
        ? await historyRequest<Result>('/run/benchmark/' + encodeURIComponent(id), 'POST', csrfToken, { inputs, explain: true }, controller.signal)
        : await postInputs<Result>(id, 'predict', inputs, controller.signal);
      if (!controller.signal.aborted) onResult({ model, fields: fields.data, values: inputs, output });
    } catch (err) {
      if (controller.signal.aborted) return;
      if (err instanceof InputValidationError) {
        setValidation(err.validation);
        focusBlocked.current = true;
      } else setError((err as Error).message);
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
                onClick={() => load(Object.fromEntries((fields.data ?? []).map(f => [f.name, f.example])), 2)}>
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
                {step < 2 && current.length > 0 && <p>Leave unknown values blank. The model fills them using its training data. Training ranges describe the data and do not define medical norms.</p>}
                {step >= 2 && <p>{filled} of {fields.data.length} inputs provided.</p>}
              </div>
              {step <= 1 && <InputGrid key={resetKey} fields={current} values={values}
                issues={[...malformed, ...(validation?.issues ?? [])]} update={update} />}
              <InputChecks validation={step >= 2 ? validation : generalIssues} fields={fields.data} />
              {step === 2 && <InputSummary fields={fields.data} values={values} />}
              {step === 3 && <p>Apply saved preprocessing and evaluate this fictional example with <strong>{model?.model}</strong>.</p>}
              {busy && <p className="loading" role="status"><LoaderCircle size={17} />
                {step === 3 ? 'Checking inputs and running the saved model…' : 'Checking inputs…'}</p>}
              {error && <Notice>{error}</Notice>}
              <div className="form-actions">
                {step > 0 && <button className="button secondary" onClick={() => malformed.length ? focusIssue() : goToStep(step - 1)}>
                  <ArrowLeft size={16} /> Previous</button>}
                <button className="button primary" onClick={advance}>
                  {step < 3 ? 'Next' : 'Run analysis'} <ArrowRight size={16} /></button>
              </div>
            </div>}
          </fieldset>}
      </section>
    </div>
  </>;
}

export function AssessmentResult({ result, csrfToken, guestOnly }: {
  result: SavedResult | null; csrfToken: string | null; guestOnly: boolean;
}) {
  const explanation = useApi<{ importance: Importance[] }>(result ? 'models/' + encodeURIComponent(result.model.id) + '/explainability' : null);
  const influential = explanation.data?.importance.filter(x => x.mean > 0).sort((a, b) => b.mean - a.mean).slice(0, 3);
  if (!result) return <><Title title="Assessment results" description="The output of the last fictional example in this session." />
    <Notice>Run a fictional assessment to see its result.</Notice>
    <div className="hero-actions"><a className="button primary" href="#assessment">Start assessment</a>
      {csrfToken && <a className="button secondary" href="#history">View My Assessments</a>}</div></>;
  return <>
    <Title title="Assessment results" description="Step 5 of 5 · Saved-model output for a fictional example." />
    <section className="panel result-banner prediction"><FlaskConical size={28} /><div>
      <p className="muted">Experimental classification · historical PCOS label</p><h2>{result.output.experimental_class}</h2>
      <p>{result.model.model} · {scenarioName[result.model.scenario]} · {result.model.features.length} inputs</p>
    </div></section>
    <Notice>The output cannot confirm or rule out PMOS. The saved model uses historical PCOS labels and has no validated clinical use.</Notice>
    <InputChecks validation={result.output.validation} fields={result.fields} />
    {!guestOnly && <SaveDemoAssessment receipt={result.output.receipt} csrfToken={csrfToken} />}
    <div className="hero-actions results-actions">
      <a className="button primary" href="#assessment/review"><ArrowLeft size={16} /> Return to assessment</a>
      <button className="button secondary" onClick={() => document.getElementById('fictional-review')?.focus()}>Review fictional inputs</button>
      <a className="button secondary" href="#assessment">Try another example</a>
    </div>
    <PredictionExplanation explanation={result.output.local_explanation} />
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
