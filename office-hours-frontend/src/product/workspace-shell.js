'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { logEvent } from './data';
import { Brand, Icon } from './ui';
import { useWorkspace } from './workspace';

const navigation = [
  ['Overview', '/workspace', 'grid'],
  ['Review inbox', '/workspace/inbox', 'inbox'],
  ['Channels', '/workspace/channels', 'link'],
  ['AI behavior', '/workspace/behavior', 'sliders'],
  ['Knowledge', '/workspace/knowledge', 'book'],
  ['Activity', '/workspace/activity', 'ledger'],
  ['Settings', '/workspace/settings', 'user'],
];

function TokenCounter({ value }) {
  const [display, setDisplay] = useState(0);
  const current = useRef(0);

  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      current.current = value;
      setDisplay(value);
      return;
    }
    let frame;
    let start;
    const from = current.current;
    function animate(time) {
      start ??= time;
      const progress = Math.min((time - start) / 450, 1);
      const next = Math.round(from + (value - from) * (1 - (1 - progress) ** 3));
      current.current = next;
      setDisplay(next);
      if (progress < 1) frame = requestAnimationFrame(animate);
    }
    frame = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(frame);
  }, [value]);

  return <span className="token-counter" title="Demo usage. One token per new sample draft set."><Icon name="token" size={17} /><span>BRR Tokens</span><strong aria-hidden="true">{display.toLocaleString('en-US')}</strong><span className="sr-only">{value} demo {value === 1 ? 'token' : 'tokens'}</span></span>;
}

export function WorkspaceShell({ children }) {
  const { ready, profile, signOut, update, theme, toggleTheme } = useWorkspace();
  const router = useRouter();
  const pathname = usePathname();
  const [openMenu, setOpenMenu] = useState(false);

  useEffect(() => {
    if (ready && !profile) router.replace('/sign-in');
  }, [profile, ready, router]);

  useEffect(() => {
    function closeOnEscape(event) {
      if (event.key === 'Escape') setOpenMenu(false);
    }
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, []);

  if (!ready || !profile) return <main className="loading-page" id="main-content" aria-busy="true"><Brand /><p role="status">Opening your workspace…</p></main>;
  const { data, name } = profile;

  return (
    <div className="workspace-shell">
      <aside className={`workspace-sidebar ${openMenu ? 'is-open' : ''}`}>
        <div className="sidebar-brand"><Brand /><button className="icon-button mobile-menu" type="button" onClick={() => setOpenMenu(!openMenu)} aria-expanded={openMenu} aria-controls="workspace-nav" aria-label="Workspace navigation"><Icon name={openMenu ? 'close' : 'menu'} /></button></div>
        <nav id="workspace-nav" className="sidebar-nav" aria-label="Workspace">
          {navigation.map(([label, href, icon]) => <Link className="sidebar-link" key={href} href={href} aria-current={pathname === href ? 'page' : undefined} onClick={() => setOpenMenu(false)}><Icon name={icon} size={18} />{label}</Link>)}
        </nav>
        <div className="sidebar-footer"><span className="profile-avatar" aria-hidden="true">{name.slice(0, 1).toUpperCase()}</span><span>{name}<small>Demo workspace</small></span></div>
      </aside>
      <div className="workspace-content">
        <header className="workspace-topbar">
          <span className="topbar-title">Your workspace</span>
          <div className="topbar-actions">
            <TokenCounter value={data.tokens} />
            <button className="button secondary compact pause-button" type="button" aria-pressed={data.paused} onClick={() => update((current) => logEvent({ ...current, paused: !current.paused }, current.paused ? 'Sending resumed' : 'Sending paused'))}><Icon name={data.paused ? 'play' : 'pause'} size={15} />{data.paused ? 'Resume sending' : 'Pause sending'}</button>
            <button className="icon-button" type="button" aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'} onClick={toggleTheme}><Icon name={theme === 'dark' ? 'sun' : 'moon'} size={18} /></button>
            <button className="icon-button" type="button" aria-label="Sign out" onClick={() => { signOut(); router.push('/sign-in'); }}><Icon name="logout" size={18} /></button>
          </div>
        </header>
        {data.paused && <div role="status" className="pause-banner"><Icon name="pause" size={16} /> Sending is paused for all channels. Drafts can still be edited.</div>}
        <main className="workspace-main" id="main-content">{children}</main>
      </div>
    </div>
  );
}
