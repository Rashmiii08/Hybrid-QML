import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Box, Minus, Move3D, Plus, RotateCcw, RotateCw, Rows3 } from 'lucide-react';
import { type Circuit, type Model, scenarioName, useApi } from './api';
import { Loading, Notice, Title } from './ui';
import { loadPreferences } from './preferences';
import './circuit.css';

const gates: Record<string, { label: string; description: string }> = {
  h: { label: 'Hadamard', description: 'Mixes the basis states of one qubit. On an initial |0⟩ state it creates an equal superposition.' },
  p: { label: 'Phase', description: 'Adds an input-dependent phase to the |1⟩ state. The angle can encode one feature or an interaction between features.' },
  cx: { label: 'Controlled X', description: 'Applies a controlled operation between two qubits. The dot marks the control and ⊕ marks the target.' },
};

// Reserve intermediate wires for vertical connectors. Display columns can exceed Qiskit depth.
function layout(circuit: Circuit) {
  const next = Array(circuit.qubits).fill(0);
  const entries = circuit.gates.map(({ wires }) => {
    const start = Math.min(...wires);
    const end = Math.max(...wires);
    const column = Math.max(...next.slice(start, end + 1));
    next.fill(column + 1, start, end + 1);
    return { start, end, column };
  });
  return { entries, columns: Math.max(...next) };
}

const initialAngle = { tilt: 36, turn: -10 };
function Diagram({ circuit }: { circuit: Circuit }) {
  const [spatial, setSpatial] = useState(() => matchMedia('(min-width: 761px) and (prefers-reduced-motion: no-preference)').matches
    && !loadPreferences().reduced && CSS.supports('transform-style', 'preserve-3d'));
  const [angle, setAngle] = useState(initialAngle);
  const [zoom, setZoom] = useState(100);
  const [selected, setSelected] = useState(0);
  const [width, setWidth] = useState(0);
  const viewport = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number; turn: number; tilt: number } | null>(null);
  const { entries, columns } = layout(circuit);
  const current = circuit.gates[selected];
  const info = gates[current.name];
  const gridWidth = 84 + columns * 58;
  const row = spatial ? 94 : 64;
  const gridHeight = row * circuit.qubits;
  const rotation = spatial ? angle.turn * Math.PI / 180 : 0;
  const scale = Math.max(.74, Math.min(1.26, (width - 42) / (gridWidth + 32))) * zoom / 100;
  const bound = (w: number, h: number) => Math.ceil(scale * (w * Math.cos(rotation) + h * Math.abs(Math.sin(rotation))));
  const rotate = (turn: number, tilt: number) => setAngle({
    turn: Math.min(32, Math.max(-32, turn)), tilt: Math.min(54, Math.max(0, tilt)),
  });
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(viewport.current!);
    return () => observer.disconnect();
  }, []);
  function jump(index: number) {
    setSelected(index);
    const view = viewport.current!;
    const button = view.querySelectorAll<HTMLButtonElement>('.gate')[index];
    const rect = button.getBoundingClientRect();
    const bounds = view.getBoundingClientRect();
    view.scrollBy({ left: rect.left - bounds.left + (rect.width - bounds.width) / 2,
      top: rect.top - bounds.top + (rect.height - bounds.height) / 2 });
  }
  return <>
    <div className="instrument">
      <div className="instrument-tools">
        <div role="group" aria-label="Circuit view">
          <button type="button" aria-pressed={spatial} onClick={() => setSpatial(true)}><Box /> 3D</button>
          <button type="button" aria-pressed={!spatial} onClick={() => setSpatial(false)}><Rows3 /> 2D</button>
        </div>
        <div role="group" aria-label="Diagram controls">
          {spatial && <>
            <button aria-label="Rotate left" title="Rotate left" disabled={angle.turn <= -32} onClick={() => rotate(angle.turn - 8, angle.tilt)}><RotateCcw /></button>
            <button aria-label="Rotate right" title="Rotate right" disabled={angle.turn >= 32} onClick={() => rotate(angle.turn + 8, angle.tilt)}><RotateCw /></button>
          </>}
          <button aria-label="Zoom out" disabled={zoom <= 60} onClick={() => setZoom(zoom - 20)}><Minus /></button>
          <button aria-label="Reset view" title="Reset view" onClick={() => {
            setAngle(initialAngle); setZoom(100); viewport.current?.scrollTo(0, 0);
          }}>{zoom}%</button>
          <button aria-label="Zoom in" disabled={zoom >= 200} onClick={() => setZoom(zoom + 20)}><Plus /></button>
        </div>
      </div>
      <div ref={viewport} className={'scope' + (spatial ? ' spatial' : '')} role="region" tabIndex={0} aria-label="Qiskit circuit diagram"
        onPointerDown={e => {
          if (!spatial || (e.target as Element).closest('button') || e.button !== 0) return;
          drag.current = { x: e.clientX, y: e.clientY, ...angle };
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={e => {
          if (!drag.current) return;
          const { turn, tilt, x, y } = drag.current;
          rotate(turn + (e.clientX - x) * .16, tilt - (e.clientY - y) * .23);
        }}
        onLostPointerCapture={() => { drag.current = null; }}>
        <div className="scope-space" style={{
          width: bound(gridWidth, gridHeight) + 40,
          height: bound(gridHeight, gridWidth) * (spatial ? Math.cos(angle.tilt * Math.PI / 180) : 1) + 60,
        }}>
          <div className="gate-plane" style={{
            gridTemplateColumns: `64px repeat(${columns},58px) 20px`,
            gridTemplateRows: `repeat(${circuit.qubits},${row}px)`,
            transform: `scale(${scale}) rotateX(${spatial ? angle.tilt : 0}deg) rotateZ(${rotation}rad)`,
          }}>
            {circuit.features.map((feature, i) => <div key={i} className={'rail' + (current.wires.includes(i) ? ' active' : '')}
              style={{ gridRow: i + 1, gridColumn: '1 / -1' }} title={feature}>q{i}</div>)}
            {circuit.gates.map(({ name, wires }, index) => {
              const { column, start, end } = entries[index];
              const target = wires[wires.length - 1];
              return <div key={index} className={'socket ' + name + (index === selected ? ' engaged' : '')}
                style={{ gridColumn: column + 2, gridRow: `${start + 1} / ${end + 2}` }}>
                {name === 'cx' && <span className="coupling" style={{ insetBlock: row / 2 }}>
                  <i style={{ top: wires[0] === start ? 0 : '100%' }} />
                </span>}
                <button type="button" className="gate" onClick={() => setSelected(index)}
                  title={(gates[name]?.label ?? name) + ' · ' + wires.map(w => 'q' + w).join(' → ')}
                  aria-label={`Gate ${index + 1}: ${name.toUpperCase()} on ${wires.map(w => 'q' + w).join(', ')}`}
                  style={{ top: (target - start + .5) * row }}
                  aria-pressed={index === selected}>{name === 'cx' ? '⊕' : name.toUpperCase()}</button>
              </div>;
            })}
          </div>
        </div>
      </div>
      <div className="scope-caption">
        {spatial ? <span><Move3D /> Drag to rotate · Scroll to pan</span> : <span>2D view · Scroll to pan</span>}
        <span>H · Hadamard</span><span>P · Phase</span><span>⊕ · Controlled X</span>
      </div>
    </div>
    <div className="gate-notes">
      <section aria-live="polite">
        <div className="stepper">
          <button aria-label="Previous gate" disabled={!selected} onClick={() => jump(selected - 1)}><ArrowLeft /></button>
          <span>Gate {selected + 1} of {circuit.gates.length}</span>
          <button aria-label="Next gate" disabled={selected === circuit.gates.length - 1} onClick={() => jump(selected + 1)}><ArrowRight /></button>
        </div>
        <h2>{info?.label ?? current.name} <small>on {current.wires.map(w => 'q' + w).join(' → ')}</small></h2>
        <p>{info?.description ?? 'Operation from the saved feature map.'}</p>
        {!!current.parameters.length && <code>{current.parameters.join(', ')}</code>}
      </section>
      <section><h3>Feature mapping</h3>
        <ul>{circuit.features.map((feature, i) => <li key={i} className={current.wires.includes(i) ? 'engaged' : ''}><code>q{i}</code> {feature}</li>)}</ul>
      </section>
    </div>
  </>;
}

export function CircuitExplorer({ models }: { models: Model[] }) {
  const [id, setId] = useState('');
  const [budget, setBudget] = useState(3);
  const path = id ? 'models/' + encodeURIComponent(id) + '/circuit' : 'circuits/study/' + budget;
  const { data, loading, error, retry } = useApi<Circuit>(path);
  return <>
    <Title title="Quantum circuit explorer" description="Inspect a Qiskit ZZ feature map. Select a gate to see how it encodes the inputs." />
    <section className="panel laboratory">
      <div className="filters">
        <label className="field"><span>Circuit source</span><select value={id} onChange={e => setId(e.target.value)}>
          <option value="">QAMO-FS study</option>
          {models.filter(m => m.available && m.qubits).map(m => <option value={m.id} key={m.id}>{scenarioName[m.scenario]} · {m.qubits} qubits · {m.cohort}</option>)}
        </select></label>
        {!id && <label className="field"><span>Feature budget</span><select value={budget} onChange={e => setBudget(Number(e.target.value))}>
          {[2, 3, 4].map(n => <option key={n} value={n}>{n} qubits</option>)}</select></label>}
      </div>
      {loading && <Loading />}
      {error && <Notice retry={retry}>{error}</Notice>}
      {data && <>
        <p className="muted">{data.qubits} qubits · depth {data.depth} · ZZ · {data.configuration.repetitions} {data.configuration.repetitions === 1 ? 'repetition' : 'repetitions'} · {data.configuration.entanglement} entanglement</p>
        <Diagram circuit={data} key={path} />
        <p className="muted">{id ? 'Loaded from a saved model bundle.' : 'Reconstructed from the recorded study configuration.'} The view shows circuit structure only.</p>
      </>}
    </section>
    <div className="two-columns">
      <section className="panel"><h2>From features to states</h2><p>Saved preprocessing scales the selected values before the ZZ map encodes them as phases. One input corresponds to one qubit. Entangling operations let the map represent interactions between inputs.</p></section>
      <section className="panel"><h2>From states to predictions</h2><p>Squared state overlap measures similarity. The classical SVM uses those similarities to separate classes. Qiskit simulates the circuit locally.</p></section>
    </div>
  </>;
}
