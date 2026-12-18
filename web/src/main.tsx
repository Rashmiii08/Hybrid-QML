import { lazy, Suspense, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Activity, ArrowRight, ArrowUpRight, BarChart3, Box, BrainCircuit, ChevronRight, ClipboardList, Database, FlaskConical, History, House, Info, Menu, ScanLine, Settings2, UserRound, Workflow, X } from 'lucide-react';
import { type Dataset, type Model, type Repeated, mean, pct, useApi } from './api';
import { Assessment, AssessmentResult, type SavedResult } from './assessment';
import { WorkbookScores, workbookSeries, signedDifference } from './findings';
import { Welcome } from './welcome';
import { Account, Profile } from './account';
import { useAuth } from './auth';
import { Terminology } from './terminology';
import { loadPreferences, savePreferences, Settings, type Preferences } from './preferences';
import { type ClassicalStudy } from './classical';

const Comparison = lazy(() => import('./research').then(module => ({ default: module.Comparison })));
const CircuitExplorer = lazy(() => import('./circuit').then(module => ({ default: module.CircuitExplorer })));
const Explainability = lazy(() => import('./research').then(module => ({ default: module.Explainability })));
const Research = lazy(() => import('./research').then(module => ({ default: module.Research })));
const ReliabilityAssessment = lazy(() => import('./reliability').then(module => ({ default: module.ReliabilityAssessment })));
const AssessmentHistory = lazy(() => import('./history').then(module => ({ default: module.AssessmentHistory })));
import { ActionLink, Brand, Loading, Metric, Notice, Title } from './ui';
import './style.css';
import './premium.css';
import './review.css';

const workspaceNav = [
  ['home', 'Command center', House], ['assessment', 'PMOS assessment', ClipboardList],
  ['results', 'Assessment results', ScanLine], ['reliability', 'Reliability assessment', Activity],
] as const;
const researchNav = [
  ['comparison', 'Model comparison', BarChart3],
  ['circuit', 'Circuit explorer', Workflow], ['explainability', 'Explainable AI', BrainCircuit],
  ['research', 'Research insights', FlaskConical], ['about', 'About the project', Info],
] as const;
const profileNav = ['profile', 'Profile', UserRound] as const;
const historyNav = ['history', 'My Assessments', History] as const;
const settingsNav = ['settings', 'Preferences', Settings2] as const;
const navigation = [...workspaceNav, ...researchNav, profileNav, historyNav, settingsNav];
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
  { to: 'assessment', icon: ClipboardList, title: 'PMOS assessment', copy: 'Explore a fictional case with a saved model.' },
  { to: 'reliability', icon: Activity, title: 'Reliability lab', copy: 'Test classification and abstention.' },
  { to: 'comparison', icon: BarChart3, title: 'Matched comparisons', copy: 'Compare SVM and QSVC on shared records.' },
  { to: 'explainability', icon: BrainCircuit, title: 'Feature importance', copy: 'See which inputs affected performance.' },
] as const;

function FoldChart({ data }: { data: Repeated }) {
  const [active, setActive] = useState<number | null>(null);
  const series = workbookSeries(data);
  if (!series) return <Notice>The study report lacks a matched fold score.</Notice>;
  const scores = series.flatMap(s => s.scores);
  const step = Math.max(.05, Math.ceil((Math.max(...scores) - Math.min(...scores)) / .15) * .05);
  const low = Math.floor(Math.min(...scores) / step) * step;
  const rows = Math.ceil((Math.max(...scores) - low) / step) || 1;
  const x = (i: number) => 46 + 92 * i;
  const y = (n: number) => 126 - (n - low) / (step * rows) * 110;
  return <div className="fold-chart">
    <div className="fold-title"><h2>Balanced accuracy</h2>
      <button onClick={() => setActive(null)} aria-pressed={active == null}>Mean</button>
    </div>
    <div className="fold-plot"><svg viewBox="0 0 432 152" role="img" aria-label="Balanced accuracy of three QSVC methods by outer fold">
      {Array.from({ length: rows + 1 }, (_, i) => {
        const score = low + i * step;
        return <g key={i}><text x="0" y={y(score) + 4}>{Math.round(score * 100)}%</text>
          <line x1="46" x2="414" y1={y(score)} y2={y(score)} stroke="#414363" strokeDasharray="3 5" /></g>;
      })}
      {series.map((s, index) => <g key={s.label} className={'series s' + index}>
        <polyline fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" points={s.scores.map((n, i) => x(i) + ',' + y(n)).join(' ')} />
        {s.scores.map((n, i) => <circle key={i} cx={x(i)} cy={y(n)} r={active === i ? 5 : 3.4} fill="currentColor" stroke="#12162b" />)}
      </g>)}
      {data.folds.map((fold, i) => <text key={fold.fold} textAnchor="middle" x={x(i)} y="149">F{fold.fold}</text>)}
    </svg>
    <div className="fold-controls" role="group" aria-label="Inspect an outer fold">
      {data.folds.map((fold, i) => <button key={fold.fold} aria-label={'Show outer fold ' + fold.fold}
        aria-pressed={active === i} onClick={() => setActive(i)} onPointerEnter={e => {
          if (e.pointerType === 'mouse') setActive(i);
        }} />)}
    </div>
    </div>
    <div className="fold-legend" aria-live="polite">
      <p>{active == null ? 'Mean across five outer folds' : 'Outer fold ' + data.folds[active].fold}</p>
      {series.map((s, i) => <div key={s.label} className={'s' + i}>
        <span />{s.label}<strong>{pct(active == null ? mean(s.scores) : s.scores[active])}</strong>
      </div>)}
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
    <section className="overview">
      <div className="overview-copy">
        <p className="eyebrow"><FlaskConical size={16} /> Research workspace</p>
        <h1>Explore PMOS patterns with <em>hybrid quantum AI</em></h1>
        <p>PMOS (formerly PCOS) research using the original PCOS dataset. Run a fictional assessment or compare saved models.</p>
        <div className="hero-actions">
          <a className="button primary" href="#assessment">Start Assessment <ArrowRight size={17} /></a>
          <a className="button secondary" href="#circuit"><Box size={17} /> Explore circuits</a>
        </div>
      </div>
      {repeated.loading && <Loading />}
      {repeated.error && <Notice retry={repeated.retry}>{repeated.error}</Notice>}
      {repeated.data && <FoldChart data={repeated.data} />}
    </section>
    {data.loading && <Loading />}
    {data.error && <Notice retry={data.retry}>{data.error}</Notice>}
    {data.data && <section className="home-metrics" aria-label="Dataset and models">
      <Metric label="Dataset records" value={data.data.records} />
      <Metric label="PCOS-positive labels" value={data.data.classes['1']} />
      <Metric label="PCOS-negative labels" value={data.data.classes['0']} />
      <Metric label="Saved experiments" value={models.length || '—'} />
    </section>}
    <div className="workspace-tools">
      <section><h2>Explore the platform</h2>
        <div className="shortcuts">
          {capabilities.map(({ to, icon: Icon, title, copy }) =>
            <a key={to} href={'#' + to}><Icon /><div><h3>{title}</h3><p>{copy}</p></div><ArrowUpRight /></a>)}
        </div>
      </section>
      <section className="milestones"><h2>Research findings</h2>
        <article>
          <ActionLink to="research/qamo">Full-workbook follow-up</ActionLink>
          {repeated.data ? <p>Repeating inner validation changed mean balanced accuracy by {signedDifference(repeated.data)} percentage points. Fold results were mixed, with greater search cost. The workbook has informed earlier studies, so results are exploratory.</p> :
            <p>Inspect the exploratory QSVC comparison across five paired folds.</p>}
        </article>
        <article>
          <ActionLink to="research/classical">View classical study</ActionLink>
          <p>{bestSymptoms ? `${pct(bestSymptoms[1].mean.balanced_accuracy)} mean balanced accuracy for symptom-only ${bestSymptoms[0]} in nested cross-validation.` :
            classical.loading ? 'Loading the classical study…' : 'Restore the classical optimization report to view its findings.'}</p>
        </article>
        <article>
          <ActionLink to="research/reliability">Explore reliability</ActionLink>
          <p>{retained ? `${pct(retained.coverage)} observed coverage for full-symptom logistic regression at its 80% policy target.` :
            reliability.loading ? 'Loading the reliability study…' : 'Restore the reliability report to view observed coverage.'}</p>
        </article>
      </section>
    </div>
  </>;
}

function About() {
  const repeated = useApi<Repeated>('research/repeated');
  return <>
    <Title title="About the project" description="Hybrid Quantum Machine Learning Platform for Early Disease Detection" />
    <Terminology />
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
  const session = useAuth();
  const requestedPage = pageFor(path);
  const guestRedirect = session.guestOnly && ['profile', 'history', 'login', 'signup'].includes(requestedPage);
  const page = guestRedirect ? 'home' : requestedPage;
  useEffect(() => {
    if (guestRedirect) location.replace('#home');
  }, [guestRedirect]);
  const [preferences, setPreferences] = useState(loadPreferences);
  const updatePreferences = (value: Preferences) => { setPreferences(value); savePreferences(value); };
  const [menu, setMenu] = useState(false);
  const closeMenu = () => {
    setMenu(false);
    requestAnimationFrame(() => document.getElementById('open-navigation')?.focus());
  };
  const [completed, setCompleted] = useState<{ scope: string | null; result: SavedResult } | null>(null);
  const result = completed?.scope === session.csrfToken ? completed.result : null;
  useEffect(() => { setCompleted(null); }, [session.csrfToken]);
  const models = useApi<Model[]>(['home', 'assessment', 'explainability', 'circuit', 'research'].includes(page) ? 'models' : null);
  useEffect(() => {
    document.documentElement.dataset.density = preferences.compact ? 'compact' : 'comfortable';
    document.documentElement.dataset.motion = preferences.reduced ? 'reduced' : 'system';
  }, [preferences]);
  useEffect(() => {
    const change = () => {
      const next = route();
      if (pageFor(next) === 'profile') session.refresh();
      setPath(next); setMenu(false); window.scrollTo(0, 0);
      requestAnimationFrame(() => document.getElementById('main-content')?.focus({ preventScroll: true }));
    };
    window.addEventListener('hashchange', change);
    return () => window.removeEventListener('hashchange', change);
  }, [session.refresh]);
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
    const wide = matchMedia('(min-width: 821px)');
    const resetDrawer = () => setMenu(false);
    wide.addEventListener('change', resetDrawer);
    window.addEventListener('keydown', close);
    return () => {
      wide.removeEventListener('change', resetDrawer);
      window.removeEventListener('keydown', close);
    };
  }, [menu]);
  if (page === 'welcome') return <Welcome signedIn={!!session.user} guestOnly={session.guestOnly} />;
  if (page === 'login' || page === 'signup') return <Account key={page} session={session} signup={page === 'signup'} />;
  const initialTab = ({ classical: 'Classical optimization', reliability: 'Reliability', qamo: 'QAMO-FS analysis' } as Record<string, string>)[path.split('/')[1]];
  const activeName = navigation.find(([id]) => id === page)?.[1];
  const modelList = models.data ?? [];
  const sidebar = (items: readonly typeof navigation[number][]) => items.map(([id, label, Icon]) =>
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
        <p>Workspace</p>{sidebar(workspaceNav)}
        <p>Research</p>{sidebar(researchNav)}
        <p>{session.guestOnly ? 'Workspace settings' : 'Account'}</p>
        {!session.guestOnly && <>
          {sidebar([historyNav])}
          {session.user || page === 'profile' ? sidebar([profileNav]) :
            <a href="#login"><UserRound size={17} /> Sign in</a>}
        </>}
        {sidebar([settingsNav])}
      </nav>
      <div className="sidebar-footer"><span className="footer-symbol"><FlaskConical size={17} /></span>
        <div><strong>CSE Mini-Project</strong><span>Research prototype</span></div></div>
    </aside>
    <div className="workspace" inert={menu}>
      <header className="topbar">
        <div className="breadcrumb">
          <button id="open-navigation" className="icon-button menu-toggle" aria-label="Open navigation" aria-controls="sidebar" aria-expanded={menu} onClick={() => setMenu(true)}><Menu size={22} /></button>
          <span className="breadcrumb-root">PMOS research</span><ChevronRight size={14} /><strong>{activeName}</strong>
        </div>
        <div className="top-status"><span />Research only</div>
      </header>
      <main key={JSON.stringify([page, session.user?.email])} className="content" id="main-content" tabIndex={-1}>
        {showModelStatus && models.error && <Notice retry={models.retry}>{models.error}</Notice>}
        <Suspense fallback={<Loading />}>
        {page === 'profile' && <Profile session={session} />}
        {page === 'settings' && <Settings value={preferences} update={updatePreferences} />}
        {page === 'home' && <Home models={modelList} />}
        {page === 'assessment' && (models.loading ? <Loading /> :
          <Assessment key={session.csrfToken ?? 'guest'} models={modelList} csrfToken={session.csrfToken}
            draft={path === "assessment/review" ? result : null} onResult={value => {
              setCompleted({ scope: session.csrfToken, result: value }); location.hash = 'results';
            }} />)}
        {page === 'reliability' && <ReliabilityAssessment key={session.csrfToken ?? 'guest'}
          csrfToken={session.csrfToken} guestOnly={session.guestOnly} />}
        {page === 'results' && <AssessmentResult result={result} csrfToken={session.csrfToken} guestOnly={session.guestOnly} />}
        {page === 'history' && <AssessmentHistory key={session.csrfToken ?? 'guest'} session={session} id={path.split('/')[1]} />}
        {page === 'comparison' && <Comparison />}
        {page === 'circuit' && <CircuitExplorer models={modelList} />}
        {page === 'explainability' && <Explainability models={modelList} />}
        {page === 'research' && <Research key={path} initialTab={initialTab} models={modelList} />}
        {page === 'about' && <About />}
        </Suspense>
        <footer className="content-footer"><strong>Qureva AI</strong><span>Hybrid Quantum-Classical Intelligence for PMOS Research</span></footer>
      </main>
    </div>
  </div>;
}

createRoot(document.getElementById('root')!).render(<App />);
