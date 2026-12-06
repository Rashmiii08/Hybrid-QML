import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Activity, ArrowRight, ArrowUpRight, BarChart3, Boxes, BrainCircuit, ChevronRight, ClipboardList, Database, FlaskConical, House, Info, Menu, ScanLine, Workflow, X } from 'lucide-react';
import { type Dataset, type Model, type Repeated, useApi } from './api';
import { Assessment, AssessmentResult, type SavedResult } from './assessment';
import { CircuitExplorer, Comparison, Explainability, Research, WorkbookScores } from './research';
import { ReliabilityAssessment } from "./reliability";
import { ActionLink, Brand, Loading, Metric, Notice, Title } from './ui';
import './style.css';

const navigation = [
  ['home', 'Command center', House], ['assessment', 'PCOS assessment', ClipboardList],
  ['results', 'Assessment results', ScanLine], ['reliability', 'Reliability assessment', Activity], ['comparison', 'Model comparison', BarChart3],
  ['circuit', 'Circuit explorer', Workflow], ['explainability', 'Explainable AI', BrainCircuit],
  ['research', 'Research insights', FlaskConical], ['about', 'About the project', Info],
] as const;
type Page = (typeof navigation)[number][0];
function currentPage(): Page {
  const path = location.hash.replace(/^#\/?/, '');
  return navigation.find(([id]) => id === path)?.[0] ?? 'home';
}

const capabilities = [
  { to: 'assessment', icon: ClipboardList, title: 'PCOS assessment', copy: 'Use a fictional profile to explore a saved model’s experimental classification.', tone: 'teal' },
  { to: 'comparison', icon: BarChart3, title: 'Model comparison', copy: 'Compare classical RBF SVM and quantum QSVC on matched evaluation records.', tone: 'blue' },
  { to: 'explainability', icon: BrainCircuit, title: 'Explainable AI', copy: 'Inspect which features influenced model performance across the dataset.', tone: 'teal' },
  { to: 'circuit', icon: Workflow, title: 'Circuit explorer', copy: 'Inspect the Qiskit gates behind the quantum kernel.', tone: 'purple' },
] as const;

function HeroDiagram() {
  return <div className="hero-visual" aria-hidden="true">
    <div className="orbital orbit-one" /><div className="orbital orbit-two" />
    <div className="diagram-card">
      <div className="diagram-heading"><Workflow size={16} /> Hybrid model pipeline</div>
      <div className="pipeline-input"><Database size={17} /> PCOS features</div>
      <div className="pipeline-fork" />
      <div className="pipeline-branches">
        <div><Activity size={18} /><span>Classical ML</span></div>
        <div><Workflow size={18} /><span>Quantum kernel</span></div>
      </div>
      <div className="pipeline-fork reverse" />
      <div className="pipeline-output"><ScanLine size={17} /> Research interpretation</div>
    </div>
  </div>;
}

function Home({ models }: { models: Model[] }) {
  const data = useApi<Dataset>('dataset');
  const repeated = useApi<Repeated>('research/repeated');
  return <>
    <section className="hero">
      <div className="hero-content">
        <p className="hero-kicker"><span /> PCOS research platform</p>
        <h1>Explore PCOS patterns through <em>hybrid quantum AI</em></h1>
        <p>An interactive platform combining classical machine learning and quantum-kernel simulation to investigate PCOS-related patterns in biomedical data.</p>
        <div className="hero-actions">
          <a className="button primary" href="#assessment">Start Assessment <ArrowRight size={17} /></a>
          <a className="button hero-secondary" href="#circuit"><Workflow size={16} /> Explore Quantum AI</a>
        </div>
      </div>
      <HeroDiagram />
    </section>
    {data.loading && <Loading />}
    {data.error && <Notice retry={data.retry}>{data.error}</Notice>}
    {data.data && <div className="metrics-grid home-metrics">
      <Metric label="Dataset records" value={data.data.records} sub="Cleaned PCOS workbook" />
      <Metric label="PCOS-positive labels" value={data.data.classes['1']} sub="Recorded diagnosis" />
      <Metric label="PCOS-negative labels" value={data.data.classes['0']} sub="Recorded diagnosis" />
      <Metric label="Saved benchmark experiments" value={models.length || '—'} sub="Classical ML and Qiskit QSVC" />
    </div>}
    <section className="section">
      <div className="section-heading"><div><h2>Explore the platform</h2><p>Start with a fictional assessment or inspect the research behind it.</p></div></div>
      <div className="module-grid">
        {capabilities.map(({ to, icon: Icon, title, copy, tone }) => <a className="module-card" key={to} href={'#' + to}>
          <span className={'module-icon ' + tone}><Icon size={21} /></span><ArrowUpRight size={16} className="module-arrow" />
          <h3>{title}</h3><p>{copy}</p>
        </a>)}
      </div>
    </section>
    <section className="section panel">
      <div className="section-heading"><div><h2>From inputs to research interpretation</h2>
        <p>The platform shows the model, its evaluation context, and the limits of the evidence.</p></div></div>
      <div className="workflow">
        <div><ClipboardList /><strong>Fictional inputs</strong><span>Use the selected model’s fields.</span></div>
        <ChevronRight className="workflow-arrow" />
        <div><Boxes /><strong>Saved-model analysis</strong><span>Run the original preprocessing and classifier.</span></div>
        <ChevronRight className="workflow-arrow" />
        <div><ScanLine /><strong>Research interpretation</strong><span>Review the output and aggregate evidence.</span></div>
      </div>
    </section>
    <section className="section panel">
      <div className="section-heading"><div><h2>Full-workbook follow-up</h2><p>Evidence from the saved exploratory study.</p></div><ActionLink to="research">Research insights</ActionLink></div>
      {repeated.loading && <Loading />}
      {repeated.error && <Notice retry={repeated.retry}>{repeated.error}</Notice>}
      {repeated.data && <WorkbookScores data={repeated.data} />}
    </section>
  </>;
}

function About() {
  const repeated = useApi<Repeated>('research/repeated');
  return <>
    <Title title="About the project" description="SIH26139 · Hybrid Quantum Machine Learning Platform for Early Disease Detection" />
    <section className="panel"><h2>Research question</h2>
      <p>How much classification performance can small, symptom-based feature sets retain, and how does a simulated quantum kernel compare with classical models under matched conditions?</p>
      <p>The workbook records historical PCOS labels. The platform investigates retrospective classification and is a research demonstration.</p>
    </section>
    <section className="panel"><h2>System architecture</h2>
      <div className="workflow">
        <div><Database /><strong>Authorized workbook</strong><span>Clean, validate, and exclude identifiers.</span></div>
        <ChevronRight className="workflow-arrow" /><div><Workflow /><strong>Python model pipeline</strong><span>Fit fold-local preprocessing, then train and evaluate.</span></div>
        <ChevronRight className="workflow-arrow" /><div><ScanLine /><strong>Qureva AI</strong><span>FastAPI serves saved inference and reports. React presents the research.</span></div>
      </div>
    </section>
    <div className="two-columns">
      <section className="panel"><h2>Models and methodology</h2><p>Logistic regression, RBF SVM and random forest provide classical baselines.
        Qiskit QSVC uses a ZZ feature map and an exact statevector fidelity kernel with classical SVM optimization.</p>
        <p>QAMO-FS searches a bounded set of feature and circuit recipes using validation performance, sensitivity, stability and resource cost.</p></section>
      <section className="panel"><h2>Dataset and evaluation</h2><p>Symptom-only inputs are evaluated separately from diagnostic-assisted fields like AMH and ultrasound. Imputation, feature selection and scaling fit on training partitions.</p>
        <p>The full-workbook follow-up uses five paired outer folds. Prior use of the dataset makes the findings exploratory.</p></section>
    </div>
    <section className="panel"><h2>Exploratory findings</h2>
      {repeated.loading && <Loading />}
      {repeated.error && <Notice retry={repeated.retry}>{repeated.error}</Notice>}
      {repeated.data && <WorkbookScores data={repeated.data} />}
    </section>
    <section className="panel"><h2>What would clinical translation require?</h2><p>An independent cohort, calibration, prospective evaluation and formal clinical review would be needed before any patient-facing use. The study did not measure hardware speedup.</p></section>
  </>;
}

function App() {
  const [page, setPage] = useState<Page>(currentPage);
  const [menu, setMenu] = useState(false);
  const [result, setResult] = useState<SavedResult | null>(null);
  const models = useApi<Model[]>('models');
  useEffect(() => {
    const change = () => { setPage(currentPage()); setMenu(false); window.scrollTo(0, 0); };
    window.addEventListener('hashchange', change);
    return () => window.removeEventListener('hashchange', change);
  }, []);
  useEffect(() => {
    if (!menu) return;
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setMenu(false); };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [menu]);
  const activeName = navigation.find(([id]) => id === page)?.[1];
  const modelList = models.data ?? [];
  const sidebar = (items: typeof navigation[number][]) => items.map(([id, label, Icon]) =>
    <a key={id} href={'#' + id} onClick={() => setMenu(false)} aria-current={page === id ? 'page' : undefined}>
      <Icon size={17} /> <span>{label}</span>{page === id && <span className="nav-dot" />}
    </a>);
  const showModelStatus = ['assessment', 'explainability', 'circuit', 'research'].includes(page);
  return <div className="shell">
    <a href="#main-content" className="skip-link" onClick={event => { event.preventDefault(); document.getElementById('main-content')?.focus(); }}>Skip to content</a>
    {menu && <button aria-label="Close navigation backdrop" className="scrim" onClick={() => setMenu(false)} />}
    <aside className={'sidebar ' + (menu ? 'menu-open' : '')} id="sidebar">
      <div className="sidebar-head"><Brand /><button type="button" className="icon-button close-menu" aria-label="Close navigation" onClick={() => setMenu(false)}><X size={20} /></button></div>
      <nav aria-label="Main navigation">
        <p>Workspace</p>{sidebar(navigation.slice(0, 4))}
        <p>Research</p>{sidebar(navigation.slice(4))}
      </nav>
      <div className="sidebar-footer"><span className="footer-symbol"><FlaskConical size={17} /></span>
        <div><strong>SIH26139</strong><span>Research prototype</span></div></div>
    </aside>
    <div className="workspace">
      <header className="topbar">
        <div className="breadcrumb">
          <button className="icon-button menu-toggle" aria-label="Open navigation" aria-controls="sidebar" aria-expanded={menu} onClick={() => setMenu(true)}><Menu size={22} /></button>
          <span className="breadcrumb-root">PCOS research</span><ChevronRight size={14} /><strong>{activeName}</strong>
        </div>
        <div className="top-status"><span />Research only</div>
      </header>
      <main className="content" id="main-content" tabIndex={-1}>
        {showModelStatus && models.error && <Notice retry={models.retry}>{models.error}</Notice>}
        {page === 'home' && <Home models={modelList} />}
        {page === 'assessment' && (models.loading ? <Loading /> :
          <Assessment models={modelList} onResult={value => { setResult(value); location.hash = 'results'; }} />)}
        {page === 'reliability' && <ReliabilityAssessment />}
        {page === 'results' && <AssessmentResult result={result} />}
        {page === 'comparison' && <Comparison />}
        {page === 'circuit' && <CircuitExplorer models={modelList} />}
        {page === 'explainability' && <Explainability models={modelList} />}
        {page === 'research' && <Research models={modelList} />}
        {page === 'about' && <About />}
        <footer className="content-footer"><strong>Qureva AI</strong><span>Hybrid Quantum-Classical Intelligence for PCOS Research</span></footer>
      </main>
    </div>
  </div>;
}

createRoot(document.getElementById('root')!).render(<App />);
