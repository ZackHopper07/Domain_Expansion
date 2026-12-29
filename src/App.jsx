import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import Header from './components/Header';
import InfoStrip from './components/InfoStrip';
import Hero from './components/Hero';
import Results from './components/Results';
import PromiseTicker from './components/PromiseTicker';
import ExtensionCards from './components/ExtensionCards';
import HowWeWork from './components/HowWeWork';
import RegistrarsStrip from './components/RegistrarsStrip';
import Faq from './components/Faq';
import Footer from './components/Footer';
import AuthScreen from './components/AuthScreen';
import Dashboard from './components/Dashboard';
import { account, searchDomain } from './api/client';
import { parseDomain, withExtension } from './utils/domain';

const IDLE = { status: 'idle', domain: '', result: null, error: null };

// #login and #signup open the full-screen auth page.
const AUTH_HASHES = { '#login': 'login', '#signup': 'signup' };

function readAuthMode() {
  return AUTH_HASHES[window.location.hash] || null;
}

function readQueryParam() {
  return new URLSearchParams(window.location.search).get('q') || '';
}

function writeQueryParam(domain) {
  const url = new URL(window.location.href);
  url.searchParams.set('q', domain);
  url.hash = '';
  window.history.replaceState(null, '', url);
}

export default function App() {
  const [query, setQuery] = useState(readQueryParam);
  const [formError, setFormError] = useState(null);
  const [search, setSearch] = useState(IDLE);

  const inputRef = useRef(null);
  const resultsHeadingRef = useRef(null);
  const latestRequest = useRef(0);
  const shouldFocusResults = useRef(false);

  const [authMode, setAuthMode] = useState(readAuthMode);
  const [user, setUser] = useState(null);
  const [logoutError, setLogoutError] = useState('');
  const sessionVersion = useRef(0);
  const [panel, setPanel] = useState(false);
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const requestVersion = useRef(0);
  const userId = user?.id;
  const dashboard = data?.user.id === userId ? data : null;
  const unread = dashboard?.alerts.filter(item => !item.seen).length || 0;

  const loadDashboard = useCallback(async () => {
    const version = ++requestVersion.current;
    try {
      const next = await account('dashboard');
      if (version !== requestVersion.current) return;
      setData(next);
      setUser(next.user);
      setMessage('');
    } catch (error) {
      if (version !== requestVersion.current) return;
      if (error.status === 401) {
        setUser(null);
        setData(null);
        setPanel(false);
        setLogoutError(error.message);
      } else setMessage(error.message);
    }
  }, []);

  useEffect(() => {
    if (!userId) return;
    const initial = setTimeout(loadDashboard, 0);
    const timer = setInterval(() => {
      if (!document.hidden) loadDashboard();
    }, 60000);
    return () => {
      clearTimeout(initial);
      clearInterval(timer);
    };
  }, [userId, panel, search.result, loadDashboard]);

  async function change(action, body) {
    if (busy) return;
    setBusy(true);
    try {
      await account(action, body);
      await loadDashboard();
      return true;
    } catch (error) {
      if (error.status === 401) await loadDashboard();
      else setMessage(error.message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    const refresh = async () => {
      const version = ++sessionVersion.current;
      try {
        const current = await account('me');
        if (version === sessionVersion.current) {
          setUser(current);
          if (!current) {
            requestVersion.current++;
            setPanel(false);
            setData(null);
          }
        }
      } catch {
        // Keep public searches available when the account service is offline.
      }
    };
    refresh();
    window.addEventListener('focus', refresh);
    return () => {
      window.removeEventListener('focus', refresh);
    };
  }, []);

  async function logout() {
    try {
      await account('logout');
      sessionVersion.current++;
      requestVersion.current++;
      setPanel(false);
      setData(null);
      setUser(null);
      setLogoutError('');
    } catch (error) {
      setLogoutError('Could not log out. ' + error.message);
    }
  }
  const openedFromSite = useRef(false);
  const savedScroll = useRef(0);

  useEffect(() => {
    const onHashChange = () => {
      const next = readAuthMode();
      setAuthMode((current) => {
        if (next && !current) {
          openedFromSite.current = true;
          savedScroll.current = window.scrollY;
        }
        return next;
      });
    };
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  // Start the auth page at the top; put the homepage back where it was.
  const firstRender = useRef(true);
  useLayoutEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    window.scrollTo({ top: authMode ? 0 : savedScroll.current, behavior: 'instant' });
  }, [authMode]);

  const closeAuth = useCallback(() => {
    if (openedFromSite.current) {
      openedFromSite.current = false;
      window.history.back();
    } else {
      // Landed straight on #login: drop the hash instead of leaving the site.
      window.history.replaceState(null, '', window.location.pathname + window.location.search);
      setAuthMode(null);
    }
  }, []);

  // Swapping between log in and sign up shouldn't add a history entry.
  const switchAuth = useCallback((mode) => {
    window.history.replaceState(null, '', `#${mode}`);
    setAuthMode(mode);
  }, []);

  const runSearch = useCallback(async (raw) => {
    const parsed = parseDomain(raw);
    if (!parsed.ok) {
      setFormError(parsed.error);
      inputRef.current?.focus();
      return;
    }

    setFormError(null);
    setQuery(parsed.domain);
    writeQueryParam(parsed.domain);
    shouldFocusResults.current = true;

    const requestId = ++latestRequest.current;
    setSearch({ status: 'loading', domain: parsed.domain, result: null, error: null });

    try {
      const result = await searchDomain(parsed.domain);
      if (requestId !== latestRequest.current) return; // a newer search replaced this one
      setSearch({ status: 'success', domain: parsed.domain, result, error: null });
    } catch (err) {
      if (requestId !== latestRequest.current) return;
      setSearch({ status: 'error', domain: parsed.domain, result: null, error: err.message });
    }
  }, []);

  // Move keyboard and screen-reader focus to the results when a new search starts.
  useEffect(() => {
    if (search.status === 'loading' && shouldFocusResults.current) {
      shouldFocusResults.current = false;
      resultsHeadingRef.current?.focus({ preventScroll: true });
      resultsHeadingRef.current?.scrollIntoView({ block: 'start' });
    }
  }, [search.status]);

  // Support shared links like /?q=mybusiness.com
  useEffect(() => {
    const initial = readQueryParam();
    if (!initial) return;
    const start = setTimeout(() => runSearch(initial), 0);
    return () => clearTimeout(start);
  }, [runSearch]);

  const pickExtension = (tld) => {
    const next = withExtension(query, tld);
    if (next) {
      runSearch(next);
    } else {
      document.getElementById('search')?.scrollIntoView({ block: 'start' });
      setFormError(`Type a name first, then we’ll check it with .${tld}.`);
      inputRef.current?.focus({ preventScroll: true });
    }
  };

  if (authMode) {
    return <AuthScreen mode={authMode} onClose={closeAuth} onSwitch={switchAuth} onSuccess={(current) => {
      sessionVersion.current++;
      setUser(current);
      setLogoutError('');
      if (readAuthMode()) closeAuth();
    }} />;
  }

  return (
    <>
      <a href="#main" className="skip-link">
        Skip to main content
      </a>
      <div id="top" />
      <Header user={user} onLogout={logout} unread={unread} onDashboard={() => setPanel(true)} />
      {panel && user && <Dashboard key={user.id} user={user} data={dashboard} busy={busy}
        error={message} change={change} retry={loadDashboard} onClose={() => setPanel(false)}
        onSearch={domain => { setPanel(false); runSearch(domain); }} />}
      {logoutError && <p className="container" role="alert">{logoutError}</p>}
      <InfoStrip />

      <main id="main">
        <Hero
          ref={inputRef}
          value={query}
          onChange={(v) => {
            setQuery(v);
            if (formError) setFormError(null);
          }}
          onSubmit={runSearch}
          onPickExtension={pickExtension}
          loading={search.status === 'loading'}
          error={formError}
        />

        {search.status !== 'idle' && (
          <Results
            user={user}
            saved={dashboard?.saved.find(item => item.domain === search.domain)}
            disabled={busy || !dashboard}
            saveError={message}
            change={change}
            ref={resultsHeadingRef}
            state={search}
            onRetry={() => runSearch(search.domain)}
            onSearch={runSearch}
          />
        )}

        <PromiseTicker />
        <ExtensionCards onPick={pickExtension} />
        <HowWeWork />
        <RegistrarsStrip />
        <Faq />
      </main>

      <Footer />
    </>
  );
}
