'use client';

import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { useState } from 'react';
import { channels, logEvent, plans, tutorial } from './data';
import { ChannelTag, Icon, PageHeading } from './ui';
import { useWorkspace } from './workspace';

export function PackageSelection() {
  const { profile: { data }, update } = useWorkspace();
  const router = useRouter();
  const query = useSearchParams();
  const [choice, setChoice] = useState(() => plans.find(({ id }) => id === query.get('plan'))?.id || data.plan || 'duo');
  const [error, setError] = useState('');
  const plan = plans.find(({ id }) => id === choice);

  function select(event) {
    event.preventDefault();
    if (choice === 'solo' && Object.keys(data.channels).length > 1) {
      setError('Disconnect one channel before switching to Solo.');
      return;
    }
    update((current) => {
      if (current.plan === choice) return current;
      const activeChannels = plan.autopilot ? current.channels : Object.fromEntries(Object.entries(current.channels).map(([key, channel]) => [key, { ...channel, autopilot: false }]));
      return logEvent({ ...current, plan: choice, channels: activeChannels }, 'Package selected', { detail: plan.name });
    });
    router.push(Object.keys(data.channels).length ? '/workspace/channels' : '/workspace/setup');
  }

  return <>
    <PageHeading title="Choose a package" description="Compare the available features and activate a demo package." />
    <form onSubmit={select} className="form-stack">
      <fieldset className="plan-grid"><legend className="sr-only">Demo packages</legend>
        {plans.map((option) => <label key={option.id} className={`plan-card plan-option ${option.id === choice ? 'featured' : ''}`}>
          <input type="radio" checked={choice === option.id} onChange={() => { setChoice(option.id); setError(''); }} name="plan" />
          <span className="plan-name">{option.name}</span><span>{option.description}</span>
          <span className="plan-feature"><Icon name="check" size={17} />{option.limits}</span>
          <span className="plan-feature"><Icon name="check" size={17} />Three editable replies</span>
          <span className="plan-feature"><Icon name="check" size={17} />{option.autopilot ? 'Per-channel Autopilot' : 'Manual review'}</span>
        </label>)}
      </fieldset>
      <div className="panel checkout-summary"><div><h2>Package summary</h2><p>{plan.name} · {plan.limits}. No charge for this demo.</p></div><button className="button primary">Continue with {plan.name}<Icon name="arrow-right" size={17} /></button></div>
      {error && <p className="notice warning" role="alert">{error} <Link href="/workspace/channels">Manage channels</Link></p>}
    </form>
  </>;
}

const sampleEmail = 'alex@example.com';
const sampleNumber = '105555001234';
const sampleAccess = 'office-hours-demo';
const sampleClientId = 'office-hours-demo-client';

function AutomationPreview({ name, data }) {
  const configuration = {
    workspace: name,
    package: plans.find(({ id }) => id === data.plan)?.name,
    channels: Object.entries(data.channels).map(([key, channel]) => ({
      channel: channels[key].label,
      account: channel.account,
      status: channel.revoked ? 'Reconnect required' : 'Sample connection',
      mode: data.paused ? 'Paused' : channel.autopilot ? 'Autopilot' : 'Manual review',
      replyWindowHours: key === 'whatsapp' ? 24 : null,
    })),
    replyOptions: ['Accept', 'Reject', 'Neutral'],
    defaultReply: data.behavior.defaultReply,
  };
  return <details className="evidence"><summary>View automation configuration preview</summary><pre className="configuration-preview">{JSON.stringify(configuration, null, 2)}</pre></details>;
}

export function Onboarding() {
  const { profile: { name, data }, update } = useWorkspace();
  const query = useSearchParams();
  const [channel, setChannel] = useState(query.get('channel') === 'whatsapp' ? 'whatsapp' : 'gmail');
  const [step, setStep] = useState(0);
  const [account, setAccount] = useState('');
  const [token, setToken] = useState('');
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);
  const steps = tutorial[channel];
  const canConnect = data.plan !== 'solo' || Boolean(data.channels[channel]) || !Object.keys(data.channels).length;

  function changeChannel(value) {
    setChannel(value);
    setStep(0);
    setAccount('');
    setToken('');
    setError('');
  }

  function connect(event) {
    event.preventDefault();
    const expected = channel === 'gmail' ? sampleEmail : sampleNumber;
    if (account.trim() !== expected || token.trim() !== (channel === 'gmail' ? sampleClientId : sampleAccess)) {
      setError('Use the sample details to complete this walkthrough.');
      return;
    }
    update((current) => logEvent({
      ...current, channels: { ...current.channels, [channel]: { account: expected, autopilot: false } },
    }, 'Sample channel connected', { channel, detail: 'Demo automation ready' }));
    setToken('');
    setDone(true);
  }

  if (!data.plan) return <><PageHeading title="Connect a channel" description="Select a demo package before starting setup." /><Link className="button primary" href="/workspace/plans">Choose a package</Link></>;
  if (done) return <>
    <PageHeading title="Demo automation is ready" description={`${channels[channel].label} is connected in your preview workspace.`} />
    <section className="panel setup-success"><span className="workflow-icon"><Icon name="check" /></span><h2>Automation preview</h2><dl className="summary-list"><div><dt>Channel</dt><dd>{channels[channel].label}</dd></div><div><dt>Sample account</dt><dd>{data.channels[channel]?.account}</dd></div><div><dt>Default mode</dt><dd>Manual review</dd></div></dl><AutomationPreview name={name} data={data} /><div className="button-row"><Link className="button primary" href="/workspace/inbox">Open review inbox<Icon name="arrow-right" size={17} /></Link><Link className="button secondary" href="/workspace/channels">Manage channels</Link></div></section>
  </>;

  return <>
    <PageHeading title="Connect a channel" description="Walk through setup with sample credentials." />
    <div className="setup-layout">
      <aside className="panel setup-nav">
        <fieldset className="form-stack"><legend>Channel</legend>{Object.entries(channels).map(([key, info]) => <label className="channel-choice" key={key}><input name="setup-channel" type="radio" checked={channel === key} onChange={() => changeChannel(key)} /><Icon name={key === 'gmail' ? 'mail' : 'chat'} size={19} />{info.label}</label>)}</fieldset>
        <ol className="steps">{steps.map(({ title }, index) => <li aria-current={step === index ? 'step' : undefined} key={title}><span>{index < step ? <Icon name="check" size={15} /> : index + 1}</span>{title}</li>)}</ol>
      </aside>
      <section className="panel setup-step" key={`${channel}-${step}`}>
        <p className="eyebrow">Step {step + 1} of {steps.length}</p><h2>{steps[step].title}</h2><p>{steps[step].body}</p>
        {!canConnect ? <p className="notice warning">Solo supports one channel. <Link href="/workspace/plans">Compare packages</Link> to add another.</p> : step === steps.length - 1 ?
          <form onSubmit={connect} className="form-stack">
            <p className="notice">Use sample values in this preview.</p>
            <label>{channel === 'gmail' ? 'Sample Gmail address' : 'Sample phone number ID'}<input type={channel === 'gmail' ? 'email' : 'text'} inputMode={channel === 'whatsapp' ? 'numeric' : undefined} value={account} onChange={(event) => setAccount(event.target.value)} autoComplete="off" required /></label>
            <label>{channel === 'whatsapp' ? 'Sample access token' : 'Sample OAuth client ID'}<input type={channel === 'whatsapp' ? 'password' : 'text'} value={token} onChange={(event) => setToken(event.target.value)} autoComplete="off" required /></label>
            <button type="button" className="button secondary sample-button" onClick={() => { setAccount(channel === 'gmail' ? sampleEmail : sampleNumber); setToken(channel === 'whatsapp' ? sampleAccess : sampleClientId); setError(''); }}>Fill sample details</button>
            {error && <p role="alert" className="notice warning">{error}</p>}
            <div className="button-row"><button type="button" className="button plain" onClick={() => setStep(step - 1)}>Back</button><button className="button primary">Connect sample channel <Icon name="arrow-right" size={17} /></button></div>
          </form> :
          <div className="button-row setup-next">{step > 0 && <button className="button plain" onClick={() => setStep(step - 1)}>Back</button>}<button className="button primary" onClick={() => setStep(step + 1)}>Continue <Icon name="arrow-right" size={17} /></button></div>}
      </section>
    </div>
  </>;
}

export function Channels() {
  const { profile: { name, data }, update } = useWorkspace();
  const [disconnect, setDisconnect] = useState('');
  const activePlan = plans.find(({ id }) => id === data.plan);
  function remove(key) {
    update((current) => {
      const next = { ...current.channels };
      delete next[key];
      return logEvent({ ...current, channels: next }, 'Channel disconnected', { channel: key });
    });
    setDisconnect('');
  }
  return <>
    <PageHeading title="Channels" description="Manage sample connections and choose how each channel handles replies."><Link className="button secondary" href="/workspace/plans">Manage package</Link></PageHeading>
    <div className="channel-grid">{Object.entries(channels).map(([key, info]) => {
      const connection = data.channels[key];
      return <section className="panel channel-panel" key={key}>
        <div className="split-line"><ChannelTag channel={key} /><span className={`status ${connection?.revoked ? 'warn' : connection ? 'ok' : ''}`}>{connection?.revoked ? 'Access revoked' : connection ? 'Connected' : 'Not connected'}</span></div>
        <h2>{info.label}</h2><p>{connection && !connection.revoked ? connection.account : info.description}</p>
        {connection ? <>
          <div className="channel-mode">
            <div><strong>Autopilot</strong><p>{!activePlan?.autopilot ? 'Available on the Autopilot package.' : 'Replies to eligible sample messages from your allowlist.'}</p></div>
            <label className="switch"><input type="checkbox" role="switch" aria-label={`${info.label} Autopilot`} checked={connection.autopilot} disabled={!activePlan?.autopilot || connection.revoked} onChange={(event) => {
              const autopilot = event.target.checked;
              update((current) => logEvent({ ...current, channels: { ...current.channels, [key]: { ...current.channels[key], autopilot } } }, autopilot ? 'Autopilot enabled' : 'Autopilot disabled', { channel: key }));
            }} /><span /></label>
          </div>
          {connection.revoked && <Link className="button secondary" href={`/workspace/setup?channel=${key}`}>Reconnect</Link>}
          {disconnect === key ? <div className="button-row"><button className="button danger" onClick={() => remove(key)}>Confirm disconnect</button><button className="button plain" onClick={() => setDisconnect('')}>Cancel</button></div> : <button className="button plain" onClick={() => setDisconnect(key)}>Disconnect</button>}
        </> : <Link className="button primary" href={`/workspace/setup?channel=${key}`}>Connect {info.label}<Icon name="arrow-right" size={17} /></Link>}
      </section>;
    })}</div>
    {Object.keys(data.channels).length > 0 && <section className="panel setup-success sample-result"><h2>Workspace automation</h2><AutomationPreview name={name} data={data} /></section>}
  </>;
}
