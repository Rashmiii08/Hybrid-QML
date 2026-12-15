import { type FormEvent, useRef, useState } from 'react';
import { ArrowRight, LockKeyhole } from 'lucide-react';
import type { AuthSession } from './auth';
import { Brand, Title } from './ui';

type AccountProps = { signup: boolean; session: AuthSession };

type FormMode = 'signup' | 'login' | 'password';

function Credentials({ mode, session }: { mode: FormMode; session: AuthSession }) {
  const signup = mode === 'signup';
  const change = mode === 'password';
  const newPassword = mode !== 'login';
  const [error, setError] = useState<{ message: string; field?: 'displayName' | 'password' | 'confirm' } | null>(null);
  const [changed, setChanged] = useState(false);
  const [pending, setPending] = useState(false);
  const displayName = useRef<HTMLInputElement>(null);
  const email = useRef<HTMLInputElement>(null);
  const current = useRef<HTMLInputElement>(null);
  const password = useRef<HTMLInputElement>(null);
  const confirm = useRef<HTMLInputElement>(null);
  const action = change ? 'Change password' : signup ? 'Create account' : 'Sign in';
  const busyLabel = change ? 'Changing password…' : signup ? 'Creating account…' : 'Signing in…';

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (session.busy || session.loading) return;
    const form = event.currentTarget;
    const name = displayName.current?.value.trim();
    if (signup && (!name || Array.from(name).length > 60 || /\p{C}/u.test(displayName.current!.value))) {
      setError({ message: 'Use 1 to 60 characters for your display name, without control characters.', field: 'displayName' });
      displayName.current!.focus();
      return;
    }
    const secret = password.current!.value;
    // Match the server's Unicode character count, including spaces.
    const length = Array.from(secret).length;
    if (newPassword && (length < 12 || length > 128 || !secret.trim())) {
      setError({ message: 'Use 12 to 128 characters, including a non-space character.', field: 'password' });
      password.current!.focus();
      return;
    }
    if (newPassword && secret !== confirm.current!.value) {
      setError({ message: 'Passwords do not match.', field: 'confirm' });
      confirm.current!.focus();
      return;
    }
    setError(null);
    setChanged(false);
    setPending(true);
    const message = change
      ? await session.changePassword(current.current!.value, secret)
      : await session.authenticate(signup, email.current!.value.trim(), secret, name);
    setPending(false);
    if (message) setError({ message });
    else if (change) {
      form.reset();
      setChanged(true);
    }
  }

  return <>
    <h2 id="account-title">{action}</h2>
    {!change && <div className="account-notice"><LockKeyhole size={18} aria-hidden="true" />
      <p>Use a fictional example for every assessment. Your account does not store assessment inputs or results.</p>
    </div>}
    <form method="post" action={'/api/auth/' + mode} onSubmit={submit}
      aria-labelledby="account-title" aria-busy={pending} onInput={() => { setError(null); setChanged(false); }}>
      <fieldset disabled={session.busy}>
        {signup && <label className="field"><span>Display name</span>
          <input name="display_name" ref={displayName} autoComplete="nickname" required placeholder="A fictional alias is fine"
            aria-invalid={error?.field === 'displayName'} aria-describedby={error?.field === 'displayName' ? 'account-error' : undefined} />
        </label>}
        {change ? <>
          <input type="hidden" autoComplete="username" name="email" value={session.user?.email} />
          <label className="field"><span>Current password</span>
            <input name="current_password" ref={current} type="password" autoComplete="current-password" required />
          </label>
        </> : <label className="field"><span>Email</span>
          <input name="email" ref={email} type="email" autoComplete="username" autoCapitalize="none" spellCheck={false} required />
        </label>}
        <label className="field"><span>{change ? 'New password' : 'Password'}</span>
          <input name={change ? 'new_password' : 'password'} ref={password} type="password" required
            autoComplete={newPassword ? 'new-password' : 'current-password'}
            aria-invalid={error?.field === 'password'}
            aria-describedby={error?.field === 'password' ? 'account-error' : newPassword ? 'password-hint' : undefined} />
        </label>
        {newPassword && <>
          <p id="password-hint" className="muted">Use 12 to 128 characters.</p>
          <label className="field"><span>{change ? 'Confirm new password' : 'Confirm password'}</span>
            <input name="confirm" ref={confirm} type="password" autoComplete="new-password" required
              aria-invalid={error?.field === 'confirm'} aria-describedby={error?.field === 'confirm' ? 'account-error' : undefined} />
          </label>
        </>}
      </fieldset>
      {(error || (!change && session.error)) && <p id="account-error" className="account-error" role="alert">{error?.message ?? session.error}</p>}
      {changed && <p className="account-success" role="status">Password changed. Other sessions have been signed out.</p>}
      <button className="button primary" type="submit" disabled={session.busy}>
        {pending ? busyLabel : action}
      </button>
    </form>
    {!change && <a className="text-link" href={signup ? '#login' : '#signup'}>{signup ? 'Back to sign in' : 'Create account'}</a>}
  </>;
}

export function Account({ signup, session }: AccountProps) {
  return <div className="welcome account-page">
    <header className="welcome-nav"><Brand />
      <a className="text-link" href="#home">{session.user ? 'Workspace' : 'Continue as Guest'} <ArrowRight size={16} /></a>
    </header>
    <main id="main-content" tabIndex={-1} className="account-layout">
      <section className="account-intro">
        <p className="eyebrow">PMOS RESEARCH WORKSPACE</p>
        <h1>Welcome to <em>Qureva AI.</em></h1>
        <p>Explore the research, compare models and try fictional assessments. All research tools are also available as a guest.</p>
      </section>
      <section className="panel account-card">
        {session.user ? <>
          <h2>You’re signed in</h2>
          <p className="account-email">{session.user.email}</p>
          {session.error && <p className="account-error" role="alert">{session.error}</p>}
          <a className="button primary" href="#home">Open workspace <ArrowRight size={16} /></a>
          <button type="button" className="button secondary" disabled={session.busy} onClick={() => session.logout()}>
            {session.busy ? 'Signing out…' : 'Sign out'}
          </button>
        </> : <>
          {session.loading ? <p role="status">Checking your session…</p> : <Credentials mode={signup ? 'signup' : 'login'} session={session} />}
          <a className="button secondary" href="#home">Continue as Guest <ArrowRight size={16} /></a>
        </>}
      </section>
    </main>
  </div>;
}

export function Profile({ session }: { session: AuthSession }) {
  return <>
    <Title title="Profile" description="Manage your Qureva AI account and password." />
    {session.error && <p className="account-error" role="alert">{session.error}</p>}
    {session.user ? <div className="two-columns account-profile">
      <section className="panel">
        <h2>Account details</h2>
        <dl>
          <dt>Display name</dt><dd><bdi>{session.user.display_name}</bdi></dd>
          <dt>Email</dt><dd><bdi>{session.user.email}</bdi></dd>
        </dl>
        <button type="button" className="button secondary" disabled={session.busy} onClick={() => session.logout()}>Sign out</button>
      </section>
      <section className="panel">
        <Credentials key={session.user.email} mode="password" session={session} />
      </section>
    </div> : session.loading ? <p role="status">Checking your session…</p> : <section className="panel account-guest">
      <h2>Guest access</h2>
      <p>Sign in to view your profile. You can keep exploring the research as a guest.</p>
      <a className="button primary" href="#login">Sign in <ArrowRight size={16} /></a>
    </section>}
  </>;
}
