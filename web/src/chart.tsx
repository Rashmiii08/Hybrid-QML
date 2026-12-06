import { ResponsiveContainer } from 'recharts';

export function Chart({ children, label }: { children: React.ReactElement; label: string }) {
  return <div className="chart" role="img" aria-label={label}><ResponsiveContainer width="100%" height={245}>
    {children}
  </ResponsiveContainer></div>;
}
