import { useEffect, useRef, useState } from 'react';
import { ArrowUpRight, Bookmark, CheckCircle2, LoaderCircle } from 'lucide-react';
import { historyRequest, type HistorySummary } from './history-api';
import './history.css';

export function SaveDemoAssessment({ receipt, csrfToken }: { receipt?: string; csrfToken: string | null }) {
  const [fictional, setFictional] = useState(false);
  const [savedId, setSavedId] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);

  async function save() {
    if (!receipt || !csrfToken || !fictional || savedId || active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setSaving(true);
    setError('');
    try {
      const saved = await historyRequest<HistorySummary>('', 'POST', csrfToken, {
        receipt, fictional,
      }, controller.signal);
      if (!controller.signal.aborted) setSavedId(saved.id);
    } catch (failure) {
      if (!controller.signal.aborted) setError((failure as Error).message);
    } finally {
      active.current = null;
      if (!controller.signal.aborted) setSaving(false);
    }
  }

  if (!csrfToken) return <p className="muted demo-save-hint">Sign in before running a demo to save it to My Assessments.</p>;
  if (!receipt) return <p className="muted demo-save-hint">Run a new fictional assessment in this session to save it.</p>;
  return <section className="panel demo-save" aria-label="Save fictional assessment">
    {savedId ? <>
      <p className="demo-save-confirmation" role="status"><CheckCircle2 size={18} aria-hidden="true" /> Demo assessment saved.</p>
      <a href={'#history/' + savedId} className="text-link">Open saved assessment <ArrowUpRight size={16} aria-hidden="true" /></a>
    </> : <>
      <div>
        <h2>Keep this demo</h2>
        <p>Save the exact fictional inputs, result and warnings to this account. Use invented values only.</p>
        <label className="demo-save-check"><input type="checkbox" checked={fictional} disabled={saving}
          onChange={event => setFictional(event.target.checked)} /> These inputs are fictional</label>
        {error && <p className="history-error" role="alert">{error}</p>}
      </div>
      <button type="button" className="button secondary" disabled={!fictional || saving} onClick={save}>
        {saving ? <LoaderCircle className="history-spinner" size={17} aria-hidden="true" /> : <Bookmark size={17} aria-hidden="true" />}
        {saving ? 'Saving demo…' : 'Save Demo Assessment'}
      </button>
    </>}
  </section>;
}
