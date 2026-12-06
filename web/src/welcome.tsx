import { ArrowRight, Atom, ClipboardCheck, FlaskConical, LockKeyhole, ShieldCheck } from 'lucide-react';
import { Brand } from './ui';

export function Welcome() {
  return <div className="welcome">
    <header className="welcome-nav">
      <Brand />
      <nav aria-label="Welcome navigation">
        <a href="#research">Research</a>
        <a href="#about">Methodology</a>
        <a className="button secondary" href="#login">Sign in</a>
      </nav>
    </header>
    <main id="main-content" tabIndex={-1} className="welcome-main">
      <section className="welcome-hero">
        <div className="welcome-copy">
          <p className="eyebrow"><span /> SIH26139 · RESEARCH PROTOTYPE</p>
          <h1>New perspectives<br className="desktop-break" /> on <em>PCOS research.</em></h1>
          <p className="welcome-description">Explore how classical machine learning, simulated quantum kernels, and uncertainty-aware models classify historical PCOS records.</p>
          <div className="hero-actions">
            <a className="button primary" href="#home">Explore Qureva AI <ArrowRight size={17} /></a>
            <a className="button secondary" href="#research">View Research</a>
          </div>
        </div>
        <figure className="welcome-art">
          <div className="art-image" aria-hidden="true" />
          <figcaption><Atom size={17} /> Classical ML <span>+</span> quantum simulation</figcaption>
        </figure>
      </section>
      <section className="welcome-explore" aria-labelledby="welcome-explore-title">
        <p className="eyebrow">INSIDE THE WORKSPACE</p>
        <h2 id="welcome-explore-title">Follow the evidence.</h2>
        <div className="welcome-features">
          <a href="#assessment"><ClipboardCheck /><div><h3>Guided assessment</h3><p>Run a saved model with fictional inputs.</p></div><ArrowRight size={17} /></a>
          <a href="#circuit"><Atom /><div><h3>Quantum circuits</h3><p>Inspect the gates behind the feature map.</p></div><ArrowRight size={17} /></a>
          <a href="#reliability"><ShieldCheck /><div><h3>Reliability study</h3><p>See why a model can decline to classify.</p></div><ArrowRight size={17} /></a>
        </div>
      </section>
      <div className="welcome-note"><FlaskConical size={17} /> Built for research and education. Use fictional examples only. Model outputs cannot confirm or rule out PCOS.</div>
    </main>
    <footer className="welcome-footer"><Brand /><span>Hybrid Quantum-Classical PCOS Research · SIH26139</span><a href="#about">About the project</a></footer>
  </div>;
}

export function AccountPreview({ signup }: { signup: boolean }) {
  return <div className="welcome account-page">
    <header className="welcome-nav"><Brand /><a className="text-link" href="#home">Continue as Guest <ArrowRight size={16} /></a></header>
    <main id="main-content" tabIndex={-1} className="account-layout">
      <section className="account-intro"><div>
        <p className="eyebrow">QUREVA AI · ACCOUNT PREVIEW</p>
        <h1>{signup ? 'Account creation preview' : 'Guest access to'} {!signup && <em>Qureva AI.</em>}</h1>
        <p>A future account could save workspace preferences. Today, all research views and fictional assessments are available in guest mode.</p>
      </div></section>
      <section className="panel account-card">
        <h2>{signup ? 'Sign up preview' : 'Sign in preview'}</h2>
        <div className="account-notice" id="account-limit"><LockKeyhole size={18} /><p>Accounts are unavailable in this research build. These fields are disabled. Use guest access to explore the demo.</p></div>
        <fieldset disabled aria-describedby="account-limit">
          {signup && <label className="field"><span>Name</span><input placeholder="Unavailable in this build" /></label>}
          <label className="field"><span>Email</span><input type="email" placeholder="Unavailable in this build" /></label>
          <label className="field"><span>Password</span><input type="password" placeholder="Unavailable in this build" /></label>
          {signup && <label className="field"><span>Confirm password</span><input type="password" placeholder="Unavailable in this build" /></label>}
        </fieldset>
        <a className="button primary" href="#home">Continue as Guest <ArrowRight size={16} /></a>
        <a className="text-link" href={signup ? '#login' : '#signup'}>{signup ? 'Back to sign in preview' : 'View sign up preview'}</a>
      </section>
    </main>
  </div>;
}
