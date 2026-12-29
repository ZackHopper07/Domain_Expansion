import { useEffect, useRef, useState } from 'react';
import { formatPrice } from '../utils/pricing';
import { CloseIcon } from './Icons';
import './Dashboard.css';

const sections = { saved: 'Saved domains', history: 'Search history', alerts: 'Price alerts', profile: 'Profile' };
const dates = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' });

export default function Dashboard({ data, user, busy, error, retry, change, onClose, onSearch }) {
  const dialog = useRef(null);
  const [section, setSection] = useState(data?.alerts.some(a => !a.seen) ? 'alerts' : 'saved');
  const [name, setName] = useState(user.name);
  const [updated, setUpdated] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const unread = data?.alerts.filter(a => !a.seen).length || 0;

  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    return () => element.close();
  }, []);

  const searchLink = domain => <button className="domain-link" onClick={() => onSearch(domain)}>{domain}</button>;
  return (
    <dialog className="dashboard" aria-labelledby="dashboard-title" ref={dialog} onCancel={onClose}>
      <header>
        <div>
          <h1 id="dashboard-title">My dashboard</h1>
          <p>{user.name}</p>
        </div>
        <button aria-label="Close dashboard" onClick={onClose}><CloseIcon size={24} /></button>
      </header>
      <nav aria-label="Account sections">
        {Object.entries(sections).map(([key, label]) => (
          <button key={key} aria-pressed={key === section} onClick={() => { setSection(key); setConfirm(false); }}>
            {label}{key === 'alerts' && unread > 0 && <span className="notification-count">{unread}</span>}
          </button>
        ))}
      </nav>
      <section aria-label={sections[section]} aria-busy={busy}>
        {error && <p role="alert">{error} <button className="domain-link" onClick={retry}>Refresh</button></p>}
        {!data && !error && <p role="status">Loading your dashboard…</p>}
        {data && section === 'saved' && <>
          <p>Track first-year USD list prices for each extension. Choose a domain to check availability again.</p>
          {!data.saved.length && <div className="account-empty">
            <h2>Keep your shortlist here</h2>
            <p>Choose Save domain in your search results to compare names later.</p>
            <a href="#search" onClick={onClose} className="btn btn-secondary">Search domains</a>
          </div>}
          <ul>{data.saved.map(({ domain, watching, at }) => (
            <li key={domain}>
              <div>{searchLink(domain)}<small>Saved {dates.format(new Date(at))}</small></div>
              <label><input type="checkbox" checked={watching} disabled={busy}
                onChange={() => change('saved', { domain, saved: true, watching: !watching })} /> Price alerts</label>
              <button className="quiet" disabled={busy} aria-label={'Remove ' + domain}
                onClick={() => change('saved', { domain, saved: false })}>Remove</button>
            </li>
          ))}</ul>
        </>}
        {data && section === 'history' && <>
          {!data.history.length ? <p>Your signed-in searches will appear here.</p> :
            <div className="account-tools">
              <p>{confirm ? 'Clear your personal search history?' : 'Your latest 50 searches'}</p>
              {confirm && <button onClick={() => setConfirm(false)}>Cancel</button>}
              <button className="quiet" disabled={busy} onClick={async () => {
                if (!confirm) setConfirm(true);
                else if (await change('history/clear')) setConfirm(false);
              }}>{confirm ? 'Yes, clear history' : 'Clear history'}</button>
            </div>}
          <ul>{data.history.map(({ domain, status, at }, i) => {
            const saved = data.saved.some(s => s.domain === domain);
            return <li key={at + i}>
              <div>{searchLink(domain)}<small>{dates.format(new Date(at))} · {status}</small></div>
              <button className="quiet" disabled={busy || saved}
                onClick={() => change('saved', { domain, saved: true })}>{saved ? 'Saved' : 'Save domain'}</button>
            </li>;
          })}</ul>
        </>}
        {data && section === 'alerts' && <>
          <div className="account-tools">
            <p>Daily checks compare each registrar’s first-year price with its last known price.</p>
            {unread > 0 && <button className="quiet" disabled={busy} onClick={() => change('alerts/read')}>Mark all read</button>}
          </div>
          {!data.alerts.length && <div className="account-empty">
            <h2>No price drops yet</h2>
            <p>Turn on price alerts for saved domains. New drops will appear here.</p>
            <button className="btn btn-secondary" onClick={() => setSection('saved')}>View saved domains</button>
          </div>}
          <ul>{data.alerts.map(a => <li key={a.id}>
            <div>{searchLink(a.domain)} {!a.seen && <strong>New</strong>}
              <small>{a.registrar} · {dates.format(new Date(a.at))}</small></div>
            <span><s>{formatPrice(a.previous)}</s> <strong>{formatPrice(a.current)}</strong></span>
          </li>)}</ul>
        </>}
        {section === 'profile' && <form onSubmit={async e => {
          e.preventDefault();
          if (await change('profile', { name })) { setName(name.trim()); setUpdated(true); }
        }}>
          <label>Display name<input required maxLength={100} autoComplete="name" value={name}
            onChange={e => { setName(e.target.value); setUpdated(false); }} /></label>
          <label>Email address<input value={user.email} readOnly /></label>
          <button className="btn btn-secondary" disabled={busy || !name.trim() || name.trim() === user.name}>Save changes</button>
          {updated && <p role="status">Profile saved.</p>}
        </form>}
      </section>
    </dialog>
  );
}
