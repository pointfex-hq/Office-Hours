'use client';

import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { useEffect, useState } from 'react';
import { Brand, Icon } from './ui';
import { plans } from './data';
import { useWorkspace } from './workspace';

export function AccountForm({ mode }) {
  const workspace = useWorkspace();
  const router = useRouter();
  const query = useSearchParams();
  const signingUp = mode === 'sign-up';
  const selectedPlan = plans.find(({ id }) => id === query.get('plan'));
  const [error, setError] = useState('');
  const [visible, setVisible] = useState(false);
  const [opening, setOpening] = useState(false);

  useEffect(() => {
    if (workspace.ready && !opening && !signingUp && query.get('demo') === '1') {
      setOpening(true);
      workspace.enter('Alex Morgan', 'alex@example.com', true);
      router.replace('/workspace');
    }
  }, [opening, query, router, signingUp, workspace]);

  function openDemo() {
    setOpening(true);
    workspace.enter('Alex Morgan', 'alex@example.com', true);
    router.push('/workspace');
  }

  function submit(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const email = fields.get('email').trim().toLowerCase();
    const name = signingUp ? fields.get('name').trim() : '';
    if (signingUp && !name) return setError('Enter a display name.');
    const exists = Object.hasOwn(workspace.profiles, email);
    if (signingUp && exists) return setError('That demo profile already exists. Sign in to open it.');
    if (!signingUp && !exists) return setError('No demo profile with that email in this browser. Create one or open the sample workspace.');
    setError('');
    workspace.enter(name, email);
    const current = exists ? workspace.profiles[email] : null;
    const next = selectedPlan ? `/workspace/plans?plan=${selectedPlan.id}` : '/workspace/plans';
    router.push(current?.data.plan ? '/workspace' : next);
  }

  return (
    <div className="account-page">
      <div className="account-brand"><Brand /></div>
      <main id="main-content" className="account-layout">
        <section className="account-card">
          <h1>{signingUp ? 'Set up your desk.' : 'Back to your desk.'}</h1>
          <p>{signingUp ? 'Create a demo workspace with sample details.' : 'Open a demo profile saved in this browser.'}</p>
          <form className="form-stack" onSubmit={submit}>
            {signingUp && <label>Display name<input name="name" placeholder="Alex Morgan" autoComplete="nickname" maxLength={80} required /></label>}
            <label>Demo email<input name="email" type="email" placeholder="alex@example.com" autoComplete="off" maxLength={160} required /></label>
            <div className="password-control">
              <label htmlFor="demo-password">Sample password</label>
              <span className="password-field"><input id="demo-password" name="password" type={visible ? 'text' : 'password'} autoComplete="new-password" minLength={8} maxLength={128} placeholder="At least 8 characters" aria-describedby="password-note" required />
                <button type="button" aria-label={visible ? 'Hide sample password' : 'Show sample password'} onClick={() => setVisible(!visible)}><Icon name={visible ? 'eye-off' : 'eye'} size={18} /></button>
              </span>
              <small id="password-note">Use a made-up password. This preview does not save or verify it.</small>
            </div>
            {error && <p className="notice warning" role="alert">{error}</p>}
            <button className="button primary" disabled={!workspace.ready || opening}>{signingUp ? 'Create demo workspace' : 'Sign in to demo'} <Icon name="arrow-right" size={18} /></button>
          </form>
          <div className="account-alternative">
            <span>{signingUp ? 'Already have a demo profile?' : 'Need a demo profile?'} <Link href={signingUp ? '/sign-in' : '/sign-up'}>{signingUp ? 'Sign in' : 'Create one'}</Link></span>
            <button type="button" className="button secondary" onClick={openDemo} disabled={!workspace.ready || opening}>{opening ? 'Opening sample workspace…' : 'Open sample workspace'}</button>
          </div>
        </section>
        <aside className="account-aside">
          <span className="account-envelope"><Icon name="mail" size={44} /></span>
          <h2>Make room for the replies that need you.</h2>
          <p>Two channels, one review queue, and the final word on what goes out.</p>
        </aside>
      </main>
    </div>
  );
}
