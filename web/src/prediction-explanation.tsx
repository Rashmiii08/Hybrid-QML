import { useId } from 'react';
import type { LocalExplanation } from './api';
import './prediction-explanation.css';

function score(value: number) {
  const magnitude = Math.abs(value);
  if (!magnitude) return '0';
  return (value < 0 ? '−' : '+') + (magnitude < 0.001 ? magnitude.toExponential(2) : magnitude.toFixed(3));
}

export function PredictionExplanation({ explanation, calibrated = false }: {
  explanation: LocalExplanation | null | undefined;
  calibrated?: boolean;
}) {
  const heading = useId();
  const visible = explanation?.contributions.slice(0, 6) ?? [];
  const maxContribution = Math.max(0, ...visible.map(item => Math.abs(item.contribution))) || 1;
  return <section className="panel local-explanation" aria-labelledby={heading}>
    <h2 id={heading}>Why this prediction?</h2>
    {explanation ? <>
      <p>These contributions show how each input moved the raw PCOS-positive class score from the fitted reference.
        The reference uses training medians for numeric fields and most frequent categories for categorical fields.</p>
      <dl className="local-scores" aria-label="Raw model scores in log-odds">
        <div><dt>Reference log-odds</dt><dd>{score(explanation.reference_score)}</dd></div>
        <div><dt>Fictional example log-odds</dt><dd>{score(explanation.raw_score)}</dd></div>
      </dl>
      <div className="contribution-axis" aria-hidden="true"><span>Lowers score</span><span>0</span><span>Raises score</span></div>
      <ol className="contribution-chart" role="list" aria-label="Largest feature contributions in log-odds">
        {visible.map(({ feature, label, contribution }) => {
          const direction = contribution < 0 ? 'lower' : contribution > 0 ? 'raise' : 'neutral';
          return <li key={feature} data-direction={direction}>
            <span className="contribution-label">{label}
              <small>{direction === 'lower' ? 'Lowers the score' : direction === 'raise' ? 'Raises the score' : 'No score change'}</small>
            </span>
            <strong>{score(contribution)}</strong>
            <span className="contribution-track" aria-hidden="true">
              <span style={{ width: `${Math.abs(contribution) / maxContribution * 50}%` }} />
            </span>
          </li>;
        })}
      </ol>
      {visible.length < explanation.contributions.length && <p className="muted">
        Showing the {visible.length} largest contributions by magnitude out of {explanation.contributions.length} inputs.
      </p>}
      <p className="muted">Log-odds are raw model-score units before calibration. {calibrated &&
        'The reliability policy uses a calibrated probability and a separate decision threshold.'}
        {' '}These model effects cannot establish a medical cause or a diagnosis.</p>
    </> : <p>Individual feature contributions are unavailable for this saved model.</p>}
  </section>;
}
