import { useEffect, useRef, useState } from 'react';
import { Activity, ArrowLeft, ArrowUpRight, ClipboardList, FlaskConical, Trash2 } from 'lucide-react';
import { metrics, pct, scenarioName, useApi } from './api';
import type { AuthSession } from './auth';
import { assessmentType, historyPath, historyRequest, recordedOutcome, type HistoryEntry, type HistoryList, type HistorySummary } from './history-api';
import { Loading, Metric, Notice, Title } from './ui';
import { InputChecks } from './validation';
import './history.css';

const localDate = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' });

function DateStamp({ timestamp }: { timestamp: number }) {
  const date = new Date(timestamp * 1000);
  return <time dateTime={date.toISOString()}>{localDate.format(date)}</time>;
}

function HistoryCard({ run, remove }: { run: HistorySummary; remove: () => void }) {
  const Icon = run.kind === 'benchmark' ? FlaskConical : Activity;
  return <article className="panel history-card">
    <div className="history-card-meta">
      <span className="history-kind" data-kind={run.kind}><Icon size={16} aria-hidden="true" /> {assessmentType(run)}</span>
      <DateStamp timestamp={run.created_at} />
    </div>
    <div>
      <h2>{run.model_name}</h2>
      <p className="muted">{scenarioName[run.scenario] ?? run.scenario}</p>
      <p className="history-outcome">{recordedOutcome(run)}</p>
    </div>
    {!!run.warnings.length && <ul className="history-warnings" aria-label="Recorded input warnings">
      {run.warnings.map((warning, index) => <li key={index}>{warning}</li>)}
      {run.warning_count > run.warnings.length && <li>{run.warning_count - run.warnings.length} more in the saved details</li>}
    </ul>}
    <div className="history-card-actions">
      <a className="button secondary small" href={'#history/' + run.id}>Open details <ArrowUpRight size={15} aria-hidden="true" /></a>
      <button className="button ghost small history-delete" onClick={remove}><Trash2 size={15} aria-hidden="true" /> Delete record</button>
    </div>
  </article>;
}

function SavedDetails({ record, remove }: { record: HistoryEntry; remove: () => void }) {
  const run = record.snapshot;
  return <>
    <div className="history-toolbar">
      <a className="text-link" href="#history"><ArrowLeft size={16} aria-hidden="true" /> My Assessments</a>
      <button className="button ghost small history-delete" onClick={remove}><Trash2 size={15} aria-hidden="true" /> Delete record</button>
    </div>
    <section className={'panel result-banner history-result ' + (run.classification === 'abstained' ? 'history-abstained' : 'prediction')}>
      <div>
        <p className="muted">{assessmentType(run)} · recorded experimental result</p>
        <h2>{recordedOutcome(run)}</h2>
        <p>{run.model_name} · {scenarioName[run.scenario] ?? run.scenario}</p>
        <p className="muted">Run <DateStamp timestamp={run.evaluated_at} /> · Saved <DateStamp timestamp={record.created_at} /></p>
      </div>
    </section>
    <Notice>This fictional demonstration uses historical PCOS labels. Its saved result cannot confirm or exclude PMOS.</Notice>
    <InputChecks validation={run.validation} fields={run.inputs} />
    {run.kind === 'benchmark' && <section className="panel history-benchmark">
      <h2>Historical model-level evaluation</h2>
      <p>Benchmark scores recorded for the saved model. They summarize {run.test_count} evaluation records after training on {run.train_count} records.</p>
      <div className="metrics-grid">
        {(['balanced_accuracy', 'sensitivity', 'specificity', 'f1'] as const)
          .filter(key => Number.isFinite(run.metrics[key]))
          .map(key => <Metric key={key} label={metrics[key]} value={key === 'f1' ? run.metrics[key].toFixed(3) : pct(run.metrics[key])} />)}
      </div>
    </section>}
    <div className="two-columns results-details">
      <section className="panel"><h2>Recorded fictional inputs</h2>
        <dl className="review-list">{run.inputs.map(field => <div key={field.name}>
          <dt>{field.label}</dt><dd className={field.value == null ? 'omitted' : undefined}>{field.choice ?? field.value ?? 'Unknown'}</dd>
        </div>)}</dl>
      </section>
      <section className="panel history-context"><h2>Recorded model context</h2>
        {run.kind === 'reliability' ? <>
          <p>Calibrated reliability policy · study fold {run.fold}</p>
          <p>Training coverage target {pct(run.target_coverage)}. The saved example is the {run.example_id} example.</p>
        </> : <p>{run.cohort === 'matched' ? 'Matched benchmark' : 'Full holdout benchmark'}
          {run.qubits != null && ` · ${run.qubits} simulated qubits`}</p>}
        <dl>
          <dt>Model identifier</dt><dd><code>{run.model_id}</code></dd>
          {run.kind === 'reliability' && <><dt>Policy version</dt><dd><code>{run.policy_version}</code></dd></>}
          <dt>Input checks</dt><dd><code>{run.validation.version}</code></dd>
        </dl>
        <details><summary>Model and report fingerprints</summary>
          <dl><dt>Model SHA-256</dt><dd><code>{run.artifact_sha256}</code></dd>
            <dt>Report SHA-256</dt><dd><code>{run.report_sha256}</code></dd></dl>
        </details>
      </section>
    </div>
  </>;
}

type Deletion = { id: string } | 'all';

export function AssessmentHistory({ session, id }: { session: AuthSession; id?: string }) {
  const list = useApi<HistoryList>(session.user && !id ? historyPath : null);
  const detail = useApi<HistoryEntry>(session.user && id ? historyPath + '/' + encodeURIComponent(id) : null);
  const [target, setTarget] = useState<Deletion | null>(null);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [deleting, setDeleting] = useState(false);
  const modal = useRef<HTMLDialogElement>(null);
  const active = useRef<AbortController | null>(null);
  const heading = useRef<HTMLDivElement>(null);

  useEffect(() => () => active.current?.abort(), []);
  useEffect(() => {
    const dialog = modal.current;
    if (!target || !dialog) return;
    dialog.showModal();
    return () => dialog.close();
  }, [target]);

  const ask = (next: Deletion) => { setError(''); setNotice(''); setTarget(next); };
  async function remove() {
    if (!target || !session.csrfToken || active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setDeleting(true);
    setError('');
    try {
      const suffix = target === 'all' ? '' : '/' + encodeURIComponent(target.id);
      await historyRequest<{ deleted: number }>(suffix, 'DELETE', session.csrfToken, undefined, controller.signal);
      if (controller.signal.aborted) return;
      setTarget(null);
      setNotice(target === 'all' ? 'Assessment history cleared.' : 'Saved demonstration deleted.');
      list.retry();
      if (id) location.hash = 'history';
      else requestAnimationFrame(() => heading.current?.focus());
    } catch (failure) {
      if (!controller.signal.aborted) setError((failure as Error).message);
    } finally {
      active.current = null;
      if (!controller.signal.aborted) setDeleting(false);
    }
  }

  return <div ref={heading} tabIndex={-1} className="history-page">
    <Title title={id ? 'Saved assessment' : 'My Assessments'}
      description={id ? 'The original fictional result and model context recorded at save time.' : 'Fictional demonstrations saved to this account.'} />
    {session.loading && <p role="status" className="muted">Checking your session…</p>}
    {!session.loading && !session.user && <section className="panel history-empty">
      <ClipboardList size={27} aria-hidden="true" />
      <h2>Sign in to view saved demonstrations</h2>
      <p>Guest assessments remain available for fictional research demonstrations.</p>
      <div className="hero-actions"><a className="button primary" href="#login">Sign in</a>
        <a className="button secondary" href="#assessment">Start a demo</a></div>
    </section>}
    {notice && <p className="history-status" role="status">{notice}</p>}
    {list.loading || detail.loading ? <Loading /> : null}
    {list.error && <Notice retry={list.retry}>{list.error}</Notice>}
    {detail.error && <><Notice retry={detail.retry}>{detail.error}</Notice>
      <a className="text-link" href="#history"><ArrowLeft size={16} aria-hidden="true" /> My Assessments</a></>}
    {list.data && (list.data.entries.length ? <>
      <div className="history-toolbar">
        <p aria-label="Saved assessment count"><strong>{list.data.entries.length}</strong> of {list.data.limit} saved demonstrations</p>
        <button className="button ghost small history-delete" onClick={() => ask('all')}><Trash2 size={15} aria-hidden="true" /> Clear history</button>
      </div>
      <div className="history-grid">{list.data.entries.map(run =>
        <HistoryCard key={run.id} run={run} remove={() => ask({ id: run.id })} />)}</div>
    </> : <section className="panel history-empty">
      <ClipboardList size={27} aria-hidden="true" />
      <h2>No saved assessments yet</h2>
      <p>Run a fictional assessment, then choose Save Demo Assessment to keep its result here.</p>
      <div className="hero-actions"><a className="button primary" href="#assessment">Start a demo</a>
        <a className="button secondary" href="#reliability">Try the reliability examples</a></div>
    </section>)}
    {detail.data && <SavedDetails record={detail.data} remove={() => ask({ id: detail.data!.id })} />}
    {target && <dialog ref={modal} className="history-dialog" aria-labelledby="history-delete-title" aria-describedby="history-delete-description"
      onCancel={event => { event.preventDefault(); if (!deleting) setTarget(null); }}>
      <h2 id="history-delete-title">{target === 'all' ? 'Clear assessment history?' : 'Delete this demonstration?'}</h2>
      <p id="history-delete-description">{target === 'all' ? 'This permanently deletes all saved demonstrations for this account.' :
        'This permanently deletes the saved inputs, result and warnings for this demonstration.'}</p>
      {error && <p className="history-error" role="alert">{error}</p>}
      <form className="history-dialog-actions" onSubmit={event => { event.preventDefault(); void remove(); }}>
        <button type="button" className="button secondary" autoFocus disabled={deleting} onClick={() => setTarget(null)}>Cancel</button>
        <button type="submit" className="button history-danger" disabled={deleting}>
          {deleting ? 'Deleting…' : target === 'all' ? 'Clear history permanently' : 'Delete permanently'}
        </button>
      </form>
    </dialog>}
  </div>;
}
