import { Title } from './ui';

export type Preferences = { compact: boolean; reduced: boolean };
const key = 'qureva-display-preferences';
export function loadPreferences(): Preferences {
  try {
    const saved = JSON.parse(localStorage.getItem(key) ?? '{}');
    return { compact: saved.compact === true, reduced: saved.reduced === true };
  } catch {
    return { compact: false, reduced: false };
  }
}
export function savePreferences(preferences: Preferences) {
  try { localStorage.setItem(key, JSON.stringify(preferences)); } catch { /* Setting remains usable in this session. */ }
}

export function Settings({ value, update }: { value: Preferences; update: (value: Preferences) => void }) {
  return <>
    <Title title="Preferences" description="Customize the workspace on this browser." />
    <section className="panel settings-panel">
      <h2>Display</h2>
      <label className="preference"><span><strong>Compact layout</strong><small>Reduce spacing between panels and controls.</small></span>
        <input type="checkbox" checked={value.compact} onChange={event => update({ ...value, compact: event.target.checked })} /></label>
      <label className="preference"><span><strong>Reduce motion</strong><small>Remove interface transitions. System motion preferences still apply.</small></span>
        <input type="checkbox" checked={value.reduced} onChange={event => update({ ...value, reduced: event.target.checked })} /></label>
      <button className="button secondary" onClick={() => update({ compact: false, reduced: false })}>Restore defaults</button>
    </section>
  </>;
}
