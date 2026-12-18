import { useEffect, useRef, useState } from 'react';
import {
  ArrowRight, ArrowUpRight, Atom, BookOpen, Box, ClipboardCheck, FlaskConical,
  Menu, Move3D, Pause, Play, RotateCcw, ShieldCheck, X,
} from 'lucide-react';
import { Brand } from './ui';
import { Terminology } from './terminology';
import { loadPreferences } from './preferences';
import type { mountSculpture } from './sculpture';
import './landing.css';

function Sculpture() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<ReturnType<typeof mountSculpture> | null>(null);
  const [ready, setReady] = useState(false);
  const [paused, setPaused] = useState(false);
  useEffect(() => {
    const element = canvas.current!;
    const media = matchMedia('(prefers-reduced-motion: reduce)');
    let disposed = false;
    const stop = () => {
      scene.current?.dispose();
      scene.current = null;
      setReady(false);
    };
    async function start() {
      if (media.matches || loadPreferences().reduced) return stop();
      try {
        const context = element.getContext('webgl2', { alpha: true, antialias: true });
        if (!context) return;
        const { mountSculpture } = await import('./sculpture');
        if (disposed || media.matches || context.isContextLost()) return;
        scene.current = mountSculpture(element, context);
        setPaused(false);
        setReady(true);
      } catch {
        stop();
      }
    }
    start();
    media.addEventListener('change', start);
    element.addEventListener('webglcontextlost', stop);
    return () => {
      disposed = true;
      media.removeEventListener('change', start);
      element.removeEventListener('webglcontextlost', stop);
      scene.current?.dispose();
    };
  }, []);
  return <figure className={'sculpture' + (ready ? ' interactive' : '')} aria-label="Abstract intertwined filaments representing classical and quantum research">
    <canvas ref={canvas} aria-hidden="true" />
    {ready && <figcaption>
      <span><Move3D size={16} /> Drag to rotate</span>
      <button type="button" aria-label={paused ? 'Resume rotation' : 'Pause rotation'} onClick={() => {
        scene.current?.pause(!paused);
        setPaused(!paused);
      }}>{paused ? <Play /> : <Pause />}</button>
      <button type="button" aria-label="Reset orientation" onClick={() => scene.current?.reset()}><RotateCcw /></button>
    </figcaption>}
  </figure>;
}

export function Welcome({ signedIn, guestOnly }: { signedIn: boolean; guestOnly: boolean }) {
  const [menu, setMenu] = useState(false);
  useEffect(() => {
    if (menu) document.querySelector<HTMLAnchorElement>('#landing-links a')?.focus();
  }, [menu]);
  return <div className="landing">
    <header className="landing-nav" onKeyDown={event => {
      if (event.key === 'Escape') {
        setMenu(false);
        document.getElementById('landing-toggle')?.focus();
      }
    }}>
      <Brand />
      <nav aria-label="Welcome navigation" id="landing-links" className={menu ? 'expanded' : ''}>
        <a href="#welcome" onClick={() => setMenu(false)} aria-current="page">Overview</a>
        <a href="#assessment">Assessment</a>
        <a href="#circuit">Circuit explorer</a>
        <a href="#research">Research</a>
      </nav>
      <div className="landing-account">
        {!guestOnly && (signedIn ? <a href="#profile">Profile</a> : <a href="#login">Sign in</a>)}
        <a href="#home" className="guest">{signedIn ? 'Workspace' : 'Guest access'} <ArrowUpRight size={16} /></a>
        <button id="landing-toggle" aria-label={menu ? 'Close menu' : 'Open menu'} aria-controls="landing-links" aria-expanded={menu} onClick={() => setMenu(!menu)}>{menu ? <X /> : <Menu />}</button>
      </div>
    </header>
    <main id="main-content" tabIndex={-1}>
      <section className="stage">
        <div className="stage-copy">
          <p className="kicker"><Atom size={18} /> Hybrid quantum machine learning</p>
          <h1>New perspectives<br /> on <em>PMOS research.</em></h1>
          <p className="intro">Explore PMOS (formerly PCOS) research using the original PCOS dataset, classical machine learning and simulated quantum kernels.</p>
          <div className="stage-actions">
            <a className="launch" href="#home">Explore Qureva AI <ArrowRight size={18} /></a>
            <a href="#research"><BookOpen size={18} /> View research</a>
          </div>
        </div>
        <Sculpture />
      </section>
      <section className="destinations" aria-label="Workspace highlights">
        {[
          { to: 'assessment', icon: ClipboardCheck, title: 'Guided assessment', description: 'Test saved models with fictional inputs.' },
          { to: 'circuit', icon: Box, title: 'Circuit explorer', description: 'Inspect real Qiskit gates in 3D.' },
          { to: 'reliability', icon: ShieldCheck, title: 'Reliability lab', description: 'See when a model abstains.' },
        ].map(({ to, icon: Icon, title, description }) =>
          <a key={to} href={'#' + to}>
            <span className="portal-icon"><Icon size={25} /></span>
            <div><h2>{title}</h2><p>{description}</p></div><ArrowUpRight size={18} />
          </a>)}
      </section>
      <Terminology />
      <section className="method">
        <div><p className="kicker"><FlaskConical size={17} /> Research methodology</p>
          <h2>What can a model tell us?</h2>
          <p>Follow a fictional case from its inputs to an experimental classification. Review the evidence behind each method and the limits of the comparison.</p>
          <a href="#about">About the project <ArrowRight size={17} /></a>
        </div>
        <div className="method-links">
          <a href="#comparison"><h3>Compare matched models</h3><ArrowUpRight /><p>How does an RBF SVM compare with QSVC on the same records and features?</p></a>
          <a href="#explainability"><h3>Explore feature importance</h3><ArrowUpRight /><p>Which inputs affected performance when researchers shuffled their values?</p></a>
          <a href="#research/reliability"><h3>Understand coverage</h3><ArrowUpRight /><p>How does accuracy change when the classifier can leave uncertain cases undecided?</p></a>
        </div>
      </section>
    </main>
    <footer><Brand /><p>Research prototype · Use fictional examples only. Model outputs cannot confirm or rule out PMOS.</p></footer>
  </div>;
}
