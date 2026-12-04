import type { ReactNode } from 'react';
import { Activity, AlertCircle, ArrowUpRight, LoaderCircle } from 'lucide-react';
import { ResponsiveContainer } from 'recharts';
import type { Model } from './api';
import { modelName } from './api';

export function Title({ title, description }: { title: string; description: string }) {
  return <header className="page-title"><h1>{title}</h1><p>{description}</p></header>;
}

export function Notice({ children, retry }: { children: ReactNode; retry?: () => void }) {
  return <div className="notice" role="status"><AlertCircle size={17} /><div>{children}</div>
    {retry && <button className="button secondary small" onClick={retry}>Retry</button>}</div>;
}

export function Loading() {
  return <p className="loading" role="status"><LoaderCircle size={17} /> Loading saved research data…</p>;
}

export function Chart({ children, label }: { children: React.ReactElement; label: string }) {
  return <div className="chart" role="img" aria-label={label}><ResponsiveContainer width="100%" height={245}>
    {children}
  </ResponsiveContainer></div>;
}

export function Metric({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return <div className="metric"><span>{label}</span><strong>{value}</strong>{sub && <small>{sub}</small>}</div>;
}

export function ModelSelect({ models, value, onChange, label = 'Saved model' }: {
  models: Model[]; value: string; onChange: (value: string) => void; label?: string;
}) {
  return <label className="field"><span>{label}</span><select value={value} onChange={event => onChange(event.target.value)}>
    {models.map(model => <option key={model.id} value={model.id}>{modelName(model)}{!model.available ? ' · file missing' : ''}</option>)}
  </select></label>;
}

export function Brand() {
  return <a className="brand" href="#home"><span className="brand-mark"><Activity size={22} /></span><span>Qureva <b>AI</b></span></a>;
}

export function ActionLink({ to, children }: { to: string; children: ReactNode }) {
  return <a href={'#' + to} className="text-link">{children}<ArrowUpRight size={15} /></a>;
}
