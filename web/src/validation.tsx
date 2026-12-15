import { useId } from 'react';
import { ArrowUpRight, CircleAlert, Info, OctagonAlert } from 'lucide-react';
import type { Feature, InputIssue, Validation } from './api';

export type Values = Record<string, number | null>;

const issueLabels: Record<InputIssue['kind'], string> = {
  invalid: 'Invalid input',
  conflict: 'Conflicting measurements',
  outside: 'Outside training range',
  unsupported: 'Unsupported input',
  unusual: 'Unusual measurement',
  context: 'Clinical interpretation unavailable',
  missing: 'Missing information',
};

type FieldLabel = Pick<Feature, 'name' | 'label'>;

function IssueNote({ issue, fields, id }: { issue: InputIssue; fields?: FieldLabel[]; id?: string }) {
  const Icon = issue.blocking ? OctagonAlert : issue.kind === 'unusual' ? CircleAlert : Info;
  const affected = fields?.filter(field => issue.fields.includes(field.name));
  const labels = affected?.map(field => field.label).join(', ');
  const source = issue.reference;
  return <div className="input-note" data-issue={issue.code} data-kind={issue.kind}
    data-blocking={issue.blocking} id={id}>
    <Icon size={17} aria-hidden="true" />
    <div>
      <strong>{issueLabels[issue.kind]}</strong>
      <p>{issue.message}</p>
      {labels && affected && (affected.length <= 3 ? <p className="issue-fields">{labels}</p> :
        <details><summary>View {affected.length} fields</summary><p className="issue-fields">{labels}</p></details>)}
      {source && <div className="input-reference">
        {fields && source.context && <p>{source.context}</p>}
        <a href={source.url} target="_blank" rel="noopener noreferrer">{source.title} <ArrowUpRight size={14} aria-hidden="true" /></a>
      </div>}
    </div>
  </div>;
}

export function InputChecks({ validation, fields }: { validation: Validation | null; fields: FieldLabel[] }) {
  if (!validation?.issues.length) return null;
  return <div className="input-checks" role="region" tabIndex={-1} aria-label="Input checks" aria-live="polite">
    {validation.issues.map((issue, index) => <IssueNote key={index} issue={issue} fields={fields} />)}
  </div>;
}

// HTML number controls can expose an empty value while the user types e.g. "1e".
// Keep that distinct from an intentionally blank input. Never serialize it as null.
function readNumber(input: HTMLInputElement) {
  if (input.validity.badInput) return NaN;
  if (input.value === '') return null;
  const value = input.valueAsNumber;
  if (value === 0 && /[1-9]/.test(input.value.split(/e/i)[0])) return NaN;
  return value;
}

type GridProps = {
  fields: Feature[];
  values: Values;
  issues: InputIssue[];
  update: (name: string, value: number | null) => void;
};

export function InputGrid({ fields, values, issues, update }: GridProps) {
  const prefix = useId();
  // One visual explanation per conflict. All related inputs describe the same note.
  const notes = issues.filter(issue => issue.kind !== 'missing').map((issue, index) => ({
    issue, id: prefix + '-note-' + index,
    owner: fields.filter(f => issue.fields.includes(f.name)).at(-1)?.name,
  }));
  return <div className="form-grid">
    {!fields.length && <p>This model has no inputs in this step. Continue to the next step.</p>}
    {fields.map((field, index) => {
      const { label, name, observed_range: range } = field;
      const value = values[name];
      const id = prefix + '-input-' + index;
      const related = notes.filter(note => note.issue.fields.includes(name));
      const hint = id + '-hint';
      const description = [hint, ...related.map(note => note.id)].join(' ');
      const invalid = related.some(note => note.issue.blocking);
      const choices = Object.entries(field.choices);
      const select = (key: string) => update(name, key === '' ? null : Number(key));
      return <div key={name} className="measurement">
        {field.kind === 'category' && choices.length === 2 ?
          <fieldset className="response-options" aria-describedby={description} aria-invalid={invalid}>
            <legend>{label}</legend>
            <div>{[...choices, ['', 'Unknown']].map(([key, text]) =>
              <label key={key}>
                <input type="radio" name={name} value={key} checked={String(value ?? '') === key}
                  onChange={() => select(key)} />
                <span>{text}</span>
              </label>)}
            </div>
          </fieldset> :
          <div className="field">
            <label htmlFor={id}>{label}</label>
            {field.kind === 'category' ?
              <select id={id} name={name} value={value ?? ''} aria-invalid={invalid} aria-describedby={description}
                onChange={event => select(event.target.value)}>
                <option value="">Unknown</option>
                {choices.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
              </select> :
              <input id={id} name={name} type="number" step="any" inputMode="decimal" placeholder="Unknown"
                aria-invalid={invalid} aria-describedby={description} defaultValue={Number.isFinite(value) ? value! : ''}
                onInput={event => update(name, readNumber(event.currentTarget))} />}
          </div>}
        <div id={hint} className="field-context">
          {field.kind === 'number' && range && <span>Observed in training · {range.join('–')}</span>}
          {field.guidance && <span>{field.guidance}</span>}
        </div>
        <div aria-live="polite">
          {related.filter(note => note.owner === name).map(note =>
            <IssueNote key={note.id} id={note.id} issue={note.issue} />)}
        </div>
      </div>;
    })}
  </div>;
}
