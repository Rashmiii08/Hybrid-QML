import { useCallback, useEffect, useRef, useState } from 'react';

type User = { email: string; display_name: string };
type Snapshot = {
  user: User | null;
  expires_at: number | null;
  csrf_token: string | null;
  guest_only?: true;
};
const guest: Snapshot = { user: null, expires_at: null, csrf_token: null };
const unavailable = 'Could not reach the account service. Try again or continue as a guest.';

class AuthError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

export function accountHeaders(csrf?: string | null, json = false) {
  return {
    ...(json && { 'Content-Type': 'application/json', 'X-Qureva-Request': '1' }),
    ...(csrf && { 'X-Qureva-Request': '1', 'X-CSRF-Token': csrf }),
  };
}

async function authRequest(path: string, body?: object, csrf?: string | null): Promise<Snapshot> {
  if (!window.isSecureContext) {
    throw new AuthError('Open Qureva on localhost or over HTTPS to use an account.', 403);
  }
  const response = await fetch('/api/auth/' + path, {
    method: body ? 'POST' : 'GET',
    mode: 'same-origin',
    credentials: 'same-origin',
    redirect: 'error',
    cache: 'no-store',
    signal: AbortSignal.timeout(15000),
    headers: accountHeaders(csrf, !!body),
    body: body && JSON.stringify(body),
  });
  if (response.status === 204) return guest;
  const data = await response.json();
  if (!response.ok) throw new AuthError(typeof data.detail === 'string' ? data.detail : unavailable, response.status);
  return data;
}

export function useAuth() {
  const [session, setSession] = useState(guest);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const writePending = useRef(false);
  const revision = useRef(0);
  const channel = useRef<BroadcastChannel | null>(null);

  const refresh = useCallback(async () => {
    if (writePending.current) return;
    const request = ++revision.current;
    try {
      const snapshot = await authRequest('session');
      if (request !== revision.current) return;
      setSession(snapshot);
      setError(null);
    } catch (failure) {
      if (request !== revision.current) return;
      setSession(guest);
      setError(failure instanceof AuthError ? failure.message : unavailable);
    } finally {
      if (request === revision.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    // Signals only. Another tab must check its own HttpOnly cookie with FastAPI.
    if ('BroadcastChannel' in window) {
      channel.current = new BroadcastChannel('qureva-account');
      channel.current.onmessage = refresh;
    }
    const visible = () => { if (!document.hidden) refresh(); };
    const restored = (event: PageTransitionEvent) => { if (event.persisted) refresh(); };
    document.addEventListener('visibilitychange', visible);
    window.addEventListener('pageshow', restored);
    return () => {
      revision.current++;
      channel.current?.close();
      document.removeEventListener('visibilitychange', visible);
      window.removeEventListener('pageshow', restored);
    };
  }, [refresh]);

  useEffect(() => {
    if (!session.expires_at) return;
    const delay = Math.max(1000, session.expires_at * 1000 - Date.now());
    const timeout = window.setTimeout(refresh, delay);
    return () => window.clearTimeout(timeout);
  }, [session.expires_at, refresh]);

  async function submit(action: 'signup' | 'login' | 'logout' | 'password', body: object) {
    if (writePending.current) return 'Please wait for the current request.';
    writePending.current = true;
    revision.current++;
    setBusy(true);
    setError(null);
    try {
      const snapshot = await authRequest(action, body, session.csrf_token);
      if (action === 'signup' || action === 'login') {
        // Confirm that the browser accepted the cookie before showing the account.
        const confirmed = await authRequest('session');
        if (!confirmed.user || confirmed.csrf_token !== snapshot.csrf_token) {
          return 'Could not confirm your session. Allow cookies for Qureva and sign in again.';
        }
      }
      setSession(snapshot);
      channel.current?.postMessage('refresh');
      if (action === 'logout') location.hash = 'welcome';
      if (action === 'signup' || action === 'login') location.hash = 'home';
      return null;
    } catch (failure) {
      const message = failure instanceof AuthError ? failure.message : unavailable;
      if (action === 'logout') setError('Sign out could not be confirmed. Please retry.');
      if (action === 'password' && failure instanceof AuthError && failure.status === 401) {
        setSession(guest);
        setError(message);
      }
      return message;
    } finally {
      writePending.current = false;
      setBusy(false);
    }
  }

  return {
    user: session.user, csrfToken: session.csrf_token, guestOnly: session.guest_only === true,
    loading, busy, error, refresh,
    authenticate: (signup: boolean, email: string, password: string, displayName?: string) =>
      submit(signup ? 'signup' : 'login', { email, password, ...(signup && { display_name: displayName }) }),
    changePassword: (current: string, next: string) =>
      submit('password', { current_password: current, new_password: next }),
    logout: () => submit('logout', {}),
  };
}

export type AuthSession = ReturnType<typeof useAuth>;
