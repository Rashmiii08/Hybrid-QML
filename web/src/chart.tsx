import { ResponsiveContainer } from 'recharts';

export function Chart({ children, label, height = 245 }: { children: React.ReactElement; label: string; height?: number }) {
  return <div className="chart" role="img" aria-label={label}><ResponsiveContainer width="100%" height={height}>
    {children}
  </ResponsiveContainer></div>;
}
