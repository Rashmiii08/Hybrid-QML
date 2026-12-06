import { lazy, Suspense, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Activity, ArrowRight, ArrowUpRight, BarChart3, Boxes, BrainCircuit, ChevronRight, ClipboardList, Database, FlaskConical, House, Info, Menu, ScanLine, Settings2, Workflow, X } from 'lucide-react';
import { type Dataset, type Model, type Repeated, pct, useApi } from './api';
import { Assessment, AssessmentResult, type SavedResult } from './assessment';
import { WorkbookScores } from './findings';
import { AccountPreview, Welcome } from './welcome';
import { loadPreferences, savePreferences, Settings, type Preferences } from './preferences';
import { type ClassicalStudy } from './classical';

const Comparison = lazy(() => import('./research').then(module => ({ default: module.Comparison })));
const CircuitExplorer = lazy(() => import('./research').then(module => ({ default: module.CircuitExplorer })));
const Explainability = lazy(() => import('./research').then(module => ({ default: module.Explainability })));
const Research = lazy(() => import('./research').then(module => ({ default: module.Research })));
const ReliabilityAssessment = lazy(() => import('./reliability').then(module => ({ default: module.ReliabilityAssessment })));
import { ActionLink, Brand, Loading, Metric, Notice, Title } from './ui';
import './style.css';
import './premium.css';
import './review.css';

const navigation = [
  ['home', 'Command center', House], ['assessment', 'PCOS assessment', ClipboardList],
  ['results', 'Assessment results', ScanLine], ['reliability', 'Reliability assessment', Activity], ['comparison', 'Model comparison', BarChart3],
  ['circuit', 'Circuit explorer', Workflow], ['explainability', 'Explainable AI', BrainCircuit],
  ['research', 'Research insights', FlaskConical], ['about', 'About the project', Info], ['settings', 'Preferences', Settings2],
] as const;
type Page = (typeof navigation)[number][0];
function route() {
  return location.hash.replace(/^#\/?/, '') || 'welcome';
}
function pageFor(path: string): Page | 'welcome' | 'login' | 'signup' {
  const head = path.split('/')[0];
  if (head === 'login' || head === 'signup') return head;
  return navigation.find(([id]) => id === head)?.[0] ?? 'welcome';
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
  const classical = useApi<ClassicalStudy>('research/classical');
  const reliability = useApi<{ models: Record<string, { curve: { target: number; mean: Record<string, number> }[] }> }>('reliability/research');
  const retained = reliability.data?.models['Full logistic']?.curve.find(row => row.target === .8)?.mean;
  const symptomModels = classical.data?.scenarios.symptoms.models ?? {};
  const bestSymptoms = Object.entries(symptomModels).filter(([key]) => key !== 'Inner-selected family')
    .sort((a, b) => b[1].mean.balanced_accuracy - a[1].mean.balanced_accuracy)[0];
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
    <section className="research-brief">
      <div className="section-heading"><div><h2>Research milestones</h2><p>Each finding belongs to its own evaluation design.</p></div></div>
      <div className="module-grid three-up">
        <article className="panel"><p className="eyebrow">CLASSICAL OPTIMIZATION</p>
          <h3>Symptom-only models</h3><p>{bestSymptoms ? `${pct(bestSymptoms[1].mean.balanced_accuracy)} mean balanced accuracy for ${bestSymptoms[0]} in nested CV.` : 'Restore the classical optimization report to view its findings.'}</p>
          <ActionLink to="research/classical">View classical study</ActionLink></article>
        <article className="panel"><p className="eyebrow">QUANTUM EVALUATION</p>
          <h3>Matched QSVC</h3><p>Explore statevector results on shared features and records.</p><ActionLink to="comparison">Compare models</ActionLink></article>
        <article className="panel"><p className="eyebrow">RELIABILITY STUDY</p>
          <h3>Abstention policy</h3><p>{retained ? `${pct(retained.coverage)} observed coverage for full-symptom logistic regression at its 80% policy target.` : 'Restore the reliability report to view observed coverage.'}</p>
          <ActionLink to="research/reliability">Explore reliability</ActionLink></article>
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
        <p>The full-workbook follow-up uses five paired outer folds. Prior use of the dataset makes the findings exploratory.</p>
        <p><a className="text-link" href="https://www.kaggle.com/datasets/prasoonkottarathil/polycystic-ovary-syndrome-pcos">Kottarathil PCOS dataset <ArrowUpRight size={15} /></a></p></section>
    </div>
    <section className="panel"><h2>Exploratory findings</h2>
      {repeated.loading && <Loading />}
      {repeated.error && <Notice retry={repeated.retry}>{repeated.error}</Notice>}
      {repeated.data && <WorkbookScores data={repeated.data} />}
    </section>
    <section className="panel"><h2>Reliability and explainability</h2><p>Fit the classifier on one training partition, calibrate on a second, and set thresholds and abstention margins on a third. Evaluate the policy on outer-fold records. Permutation importance describes aggregate performance changes after shuffling an input.</p>
      <ActionLink to="research/reliability">Review calibration and coverage</ActionLink></section>
    <section className="panel"><h2>What would clinical translation require?</h2><p>An independent cohort, calibration, prospective evaluation and formal clinical review would be needed before any patient-facing use. The study did not measure hardware speedup.</p></section>
  </>;
}

function App() {
  const [path, setPath] = useState(route);
  const page = pageFor(path);
  const [preferences, setPreferences] = useState(loadPreferences);
  const updatePreferences = (value: Preferences) => { setPreferences(value); savePreferences(value); };
  const [menu, setMenu] = useState(false);
  const closeMenu = () => {
    setMenu(false);
    requestAnimationFrame(() => document.getElementById('open-navigation')?.focus());
  };
  const [result, setResult] = useState<SavedResult | null>(null);
  const models = useApi<Model[]>(['home', 'assessment', 'explainability', 'circuit', 'research'].includes(page) ? 'models' : null);
  useEffect(() => {
    document.documentElement.dataset.density = preferences.compact ? 'compact' : 'comfortable';
    document.documentElement.dataset.motion = preferences.reduced ? 'reduced' : 'system';
  }, [preferences]);
  useEffect(() => {
    const change = () => {
      setPath(route()); setMenu(false); window.scrollTo(0, 0);
      requestAnimationFrame(() => document.getElementById('main-content')?.focus({ preventScroll: true }));
    };
    window.addEventListener('hashchange', change);
    return () => window.removeEventListener('hashchange', change);
  }, []);
  useEffect(() => {
    if (!menu) return;
    document.getElementById('close-navigation')?.focus();
    const close = (event: KeyboardEvent) => {
      if (event.key === 'Escape') closeMenu();
      if (event.key !== 'Tab') return;
      const entries = document.querySelectorAll<HTMLElement>('#sidebar a[href], #sidebar button');
      const first = entries[0], last = entries[entries.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault(); last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault(); first?.focus();
      }
    };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [menu]);
  if (page === 'welcome') return <Welcome />;
  if (page === 'login' || page === 'signup') return <AccountPreview key={page} signup={page === 'signup'} />;
  const initialTab = ({ classical: 'Classical optimization', reliability: 'Reliability' } as Record<string, string>)[path.split('/')[1]];
  const activeName = navigation.find(([id]) => id === page)?.[1];
  const modelList = models.data ?? [];
  const sidebar = (items: typeof navigation[number][]) => items.map(([id, label, Icon]) =>
    <a key={id} href={'#' + id} onClick={() => setMenu(false)} aria-current={page === id ? 'page' : undefined}>
      <Icon size={17} /> <span>{label}</span>{page === id && <span className="nav-dot" />}
    </a>);
  const showModelStatus = ['assessment', 'explainability', 'circuit', 'research'].includes(page);
  return <div className="shell">
    <a href="#main-content" className="skip-link" tabIndex={menu ? -1 : 0} onClick={event => { event.preventDefault(); document.getElementById('main-content')?.focus(); }}>Skip to content</a>
    {menu && <button aria-label="Close navigation backdrop" className="scrim" tabIndex={-1} onClick={closeMenu} />}
    <aside className={'sidebar ' + (menu ? 'menu-open' : '')} id="sidebar" role={menu ? "dialog" : undefined} aria-label={menu ? "Workspace navigation" : undefined} aria-modal={menu || undefined}>
      <div className="sidebar-head"><Brand /><button type="button" id="close-navigation" className="icon-button close-menu" aria-label="Close navigation" onClick={closeMenu}><X size={20} /></button></div>
      <nav aria-label="Main navigation">
        <p>Workspace</p>{sidebar(navigation.slice(0, 4))}
        <p>Research</p>{sidebar(navigation.slice(4))}
      </nav>
      <div className="sidebar-footer"><span className="footer-symbol"><FlaskConical size={17} /></span>
        <div><strong>SIH26139</strong><span>Research prototype</span></div></div>
    </aside>
    <div className="workspace" inert={menu}>
      <header className="topbar">
        <div className="breadcrumb">
          <button id="open-navigation" className="icon-button menu-toggle" aria-label="Open navigation" aria-controls="sidebar" aria-expanded={menu} onClick={() => setMenu(true)}><Menu size={22} /></button>
          <span className="breadcrumb-root">PCOS research</span><ChevronRight size={14} /><strong>{activeName}</strong>
        </div>
        <div className="top-status"><span />Research only</div>
      </header>
      <main className="content" id="main-content" tabIndex={-1}>
        {showModelStatus && models.error && <Notice retry={models.retry}>{models.error}</Notice>}
        <Suspense fallback={<Loading />}>
        {page === 'settings' && <Settings value={preferences} update={updatePreferences} />}
        {page === 'home' && <Home models={modelList} />}
        {page === 'assessment' && (models.loading ? <Loading /> :
          <Assessment models={modelList} draft={path === "assessment/review" ? result : null} onResult={value => { setResult(value); location.hash = 'results'; }} />)}
        {page === 'reliability' && <ReliabilityAssessment />}
        {page === 'results' && <AssessmentResult result={result} />}
        {page === 'comparison' && <Comparison />}
        {page === 'circuit' && <CircuitExplorer models={modelList} />}
        {page === 'explainability' && <Explainability models={modelList} />}
        {page === 'research' && <Research key={path} initialTab={initialTab} models={modelList} />}
        {page === 'about' && <About />}
        </Suspense>
        <footer className="content-footer"><strong>Qureva AI</strong><span>Hybrid Quantum-Classical Intelligence for PCOS Research</span></footer>
      </main>
    </div>
  </div>;
}

createRoot(document.getElementById('root')!).render(<App />);
