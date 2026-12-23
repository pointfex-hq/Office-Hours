'use client';

import Link from 'next/link';
import { useState } from 'react';
import { channels, createSampleMessage, logEvent, messageHold, plans, previewReply, replyTypes, voiceSamples } from './data';
import { ChannelTag, Empty, Icon, PageHeading } from './ui';
import { useWorkspace } from './workspace';

const behaviorFields = [
  ['role', 'Role and purpose', 'What should Office Hours help with?'],
  ['tone', 'Reply tone', 'Describe the tone you want in a reply.'],
  ['instructions', 'Instructions', 'List the rules to follow when drafting.'],
  ['exceptions', 'Exceptions', 'Enter phrases separated by commas or line breaks. Matching demo messages stay in review.'],
  ['allowlist', 'Autopilot allowlist', 'Enter sample email addresses or sender IDs separated by commas.'],
];

export function Behavior() {
  const { profile: { data }, update } = useWorkspace();
  const [values, setValues] = useState(data.behavior);
  const [saved, setSaved] = useState('');

  return <>
    <PageHeading title="AI behavior" description="Set the purpose, tone and boundaries for replies."><Link className="button secondary" href="/workspace/preview">Try reply preview<Icon name="arrowUp" size={16} /></Link></PageHeading>
    <div className="settings-grid">
      <form className="panel form-stack settings-form" onSubmit={(event) => { event.preventDefault(); update((current) => logEvent({ ...current, behavior: values }, 'AI behavior updated')); setSaved('Behavior saved.'); }}>
        {behaviorFields.map(([key, label, hint]) => <label key={key}>{label}<small>{hint}</small><textarea rows={key === 'instructions' || key === 'exceptions' ? 3 : 2} value={values[key]} onChange={(event) => {
          const value = event.target.value; setValues((previous) => ({ ...previous, [key]: value })); setSaved('');
        }} /></label>)}
        <div className="form-field"><label htmlFor="default-reply">Default Autopilot reply</label><select id="default-reply" value={values.defaultReply} onChange={(event) => { setValues({ ...values, defaultReply: event.target.value }); setSaved(''); }}>{replyTypes.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}</select></div>
        <div className="button-row"><button className="button primary">Save behavior</button><span className="feedback" role="status">{saved}</span></div>
      </form>
      <aside className="settings-aside">
        <section className="panel overview-tip"><Icon name="book" size={22} /><h2>Knowledge</h2><p>Publish answers and facts you want available for review.</p><Link href="/workspace/knowledge">Manage knowledge<Icon name="arrow-right" size={16} /></Link></section>
        <section className="panel overview-tip"><Icon name="feather" size={22} /><h2>Writing voice</h2><p>Write a style guide for email and chat.</p><Link href="/workspace/voice">Edit voice<Icon name="arrow-right" size={16} /></Link></section>
      </aside>
    </div>
  </>;
}

export function Knowledge() {
  const { profile: { data }, update } = useWorkspace();
  const [filter, setFilter] = useState('');
  const [editing, setEditing] = useState(null);
  const [feedback, setFeedback] = useState('');
  const visible = data.knowledge.filter(({ title, body }) => `${title} ${body}`.toLowerCase().includes(filter.trim().toLowerCase()));

  function save(event) {
    event.preventDefault();
    if (!editing.title.trim() || !editing.body.trim()) return setFeedback('Enter a title and some information before saving.');
    const status = event.nativeEvent.submitter?.value || 'draft';
    const entry = { ...editing, title: editing.title.trim(), body: editing.body.trim(), id: editing.id || crypto.randomUUID(), status, version: status === 'published' ? (editing.version || 0) + 1 : editing.version || 0 };
    update((current) => {
      const knowledge = current.knowledge.some(({ id }) => id === entry.id) ? current.knowledge.map((item) => item.id === entry.id ? entry : item) : [entry, ...current.knowledge];
      return logEvent({ ...current, knowledge }, status === 'published' ? 'Knowledge published' : 'Knowledge draft saved', { detail: entry.title });
    });
    setEditing(null);
    setFeedback(status === 'published' ? 'Knowledge note published.' : 'Knowledge draft saved.');
  }

  return <>
    <PageHeading title="Knowledge" description="Manage the facts and instructions available to your desk."><button className="button primary" onClick={() => { setEditing({ title: '', body: '' }); setFeedback(''); }}><Icon name="plus" size={17} />New note</button></PageHeading>
    {editing && <form className="panel form-stack settings-form knowledge-editor" onSubmit={save}>
      <h2>{editing.id ? 'Edit knowledge note' : 'New knowledge note'}</h2>
      <label>Title<input value={editing.title} onChange={(event) => setEditing({ ...editing, title: event.target.value })} autoFocus required /></label>
      <label>Information<textarea rows={5} value={editing.body} onChange={(event) => setEditing({ ...editing, body: event.target.value })} required /></label>
      <div className="button-row"><button className="button primary" value="published">Publish note</button><button className="button secondary" value="draft">Save draft</button><button className="button plain" type="button" onClick={() => setEditing(null)}>Cancel</button></div>
    </form>}
    <p className="feedback" role="status">{feedback}</p>
    <div className="panel knowledge-list">
      <label className="search-box"><Icon name="search" size={18} /><span className="sr-only">Search knowledge</span><input type="search" placeholder="Search knowledge" value={filter} onChange={(event) => setFilter(event.target.value)} /></label>
      {visible.length ? visible.map((item) => <details className="knowledge-note" key={item.id}>
        <summary><span>{item.title}</span><span className={`status ${item.status === 'published' ? 'ok' : ''}`}>{item.status === 'published' ? `Published · v${item.version}` : item.status === 'retired' ? 'Retired' : 'Draft'}</span></summary>
        <p>{item.body}</p><div className="button-row"><button className="button secondary" onClick={() => { setEditing(item); setFeedback(''); }}>Edit note</button>{item.status !== 'retired' && <button className="button plain" onClick={() => {
          update((current) => logEvent({ ...current, knowledge: current.knowledge.map((note) => note.id === item.id ? { ...note, status: 'retired' } : note) }, 'Knowledge retired', { detail: item.title }));
          setFeedback('Knowledge note retired.');
        }}>Retire note</button>}</div>
      </details>) : <Empty title="No matching notes" icon="book"><p>Try a different search or add a note.</p></Empty>}
    </div>
  </>;
}

export function Voice() {
  const { profile: { data }, update } = useWorkspace();
  const [voice, setVoice] = useState(data.voice);
  const [saved, setSaved] = useState(false);
  return <>
    <PageHeading title="Writing voice" description="Describe how replies should read across your channels."><Link className="button secondary" href="/workspace/behavior">Back to AI behavior</Link></PageHeading>
    <div className="settings-grid">
      <form className="panel form-stack settings-form" onSubmit={(event) => { event.preventDefault(); update((current) => logEvent({ ...current, voice }, 'Writing voice published')); setSaved(true); }}>
        <label>Style guide<textarea rows={8} value={voice} onChange={(event) => { setVoice(event.target.value); setSaved(false); }} required /></label>
        <div className="button-row"><button className="button primary">Publish voice</button><span className="feedback" role="status">{saved ? 'Writing voice published.' : ''}</span></div>
      </form>
      <section className="panel overview-tip"><h2>Example replies</h2><p>Review the sample replies when writing your own style guide.</p><details className="evidence"><summary>Show writing samples</summary><ul className="voice-samples">{voiceSamples.map((sample) => <li key={sample}>{sample}</li>)}</ul></details></section>
    </div>
  </>;
}

export function Preview() {
  const { profile: { name, data }, update } = useWorkspace();
  const [selected, setSelected] = useState('gmail');
  const [scenario, setScenario] = useState('routine');
  const [noteId, setNoteId] = useState('');
  const [sampleId, setSampleId] = useState('');
  const [replayStatus, setReplayStatus] = useState('');
  const result = data.messages.find(({ id }) => id === sampleId);
  const connection = data.channels[selected];
  const publishedNotes = data.knowledge.filter(({ status }) => status === 'published');

  function revokeSampleConnection() {
    update((current) => {
      const connection = current.channels[selected];
      if (!connection || connection.revoked) return current;
      const updated = { ...connection, revoked: true, autopilot: false };
      return logEvent({ ...current, channels: { ...current.channels, [selected]: updated } }, 'Sample access revoked', { channel: selected, detail: 'Reconnect to continue sending demo replies' });
    });
  }

  function simulate(event) {
    event.preventDefault();
    const sample = createSampleMessage(selected, name.split(' ')[0], crypto.randomUUID());
    if (scenario === 'expired') {
      sample.receivedAt -= 25 * 3600000;
    } else if (scenario === 'exception') {
      sample.confidence = 'exception';
      sample.subject = 'Exception request';
      sample.body = 'Could you make an exception to the policy for this request?';
    } else if (scenario === 'unknown') {
      sample.confidence = 'exception';
      sample.simulateMissingReceipt = true;
    } else if (scenario === 'group') {
      sample.confidence = 'exception';
      sample.hold = 'This Gmail list message is held for a human handoff.';
      sample.subject = 'Mailing list update';
    } else if (scenario === 'phrase') {
      const phrase = data.behavior.exceptions.split(/[,\n]/).map((item) => item.trim()).find(Boolean);
      sample.body = phrase ? `Can you help me with ${phrase}?` : 'Could you review this policy exception?';
      if (!phrase) sample.confidence = 'exception';
    }
    setReplayStatus('');
    setSampleId(sample.id);
    update((current) => {
      const connection = current.channels[selected];
      const allowlist = current.behavior.allowlist.toLowerCase().split(',').map((item) => item.trim());
      const exceptionMatch = current.behavior.exceptions.toLowerCase().split(/[,\n]/)
        .map((item) => item.trim()).some((phrase) => phrase && sample.body.toLowerCase().includes(phrase));
      const note = current.knowledge.find(({ id, status }) => id === noteId && status === 'published');
      const messageDrafts = note ? {
        ...sample, evidence: [{ sectionId: note.id, title: note.title, excerpt: note.body }],
        variables: { ...sample.variables, reference: note.body },
        options: { ...sample.options, neutral: 'Hi {{name}},\n\nHere’s the relevant information.\n\n{{reference}}\n\nThanks,\n{{signer}}' },
      } : sample;
      const eligible = !current.paused && connection?.autopilot && !connection.revoked
        && allowlist.includes(sample.sender.toLowerCase()) && !messageHold(sample) && !exceptionMatch && sample.confidence === 'routine' && !note;
      const choice = current.behavior.defaultReply;
      const delivery = eligible ? { mode: 'Autopilot', choice, reply: previewReply(sample.options[choice], sample.variables), variables: sample.variables, receipt: `demo-${sample.id.slice(0, 8)}` } : null;
      const message = delivery ? { ...messageDrafts, status: 'sent', result: delivery } : {
        ...messageDrafts,
        reviewReason: exceptionMatch ? 'Matches an exception phrase in AI behavior.' : note ? 'Review the selected knowledge note before approving.' : sample.confidence === 'exception' ? 'This sample needs a human decision.' : '',
      };
      return logEvent({ ...current, messages: [message, ...current.messages], tokens: current.tokens + 1 },
        delivery ? 'Reply sent in demo' : 'Sample message added to review',
        { channel: selected, subject: sample.subject, detail: delivery ? 'Autopilot' : messageHold(sample) ? 'Held' : 'Manual review', ...delivery },
      );
    });
  }

  function replay() {
    update((current) => {
      const previous = current.messages.find(({ id }) => id === sampleId);
      if (!previous) return current;
      return logEvent(current, 'Duplicate sample event ignored', { channel: previous.channel, subject: previous.subject });
    });
    setReplayStatus('This sample was already processed. The original review and delivery status are unchanged.');
  }

  return <>
    <PageHeading title="Reply preview" description="Simulate an inbound message to check how your workspace handles it." />
    <div className="settings-grid">
      <form className="panel form-stack settings-form" onSubmit={simulate}>
        <div className="form-field"><label htmlFor="sample-channel">Channel</label><select id="sample-channel" value={selected} onChange={(event) => { setSelected(event.target.value); setScenario('routine'); }}><option value="gmail">Gmail</option><option value="whatsapp">WhatsApp Business</option></select></div>
        <div className="form-field"><label htmlFor="sample-scenario">Sample scenario</label><select id="sample-scenario" value={scenario} onChange={(event) => setScenario(event.target.value)}><option value="routine">Routine request from sample sender</option><option value="exception">Exception that needs review</option><option value="phrase">Test a saved exception phrase</option><option value="unknown">Delivery receipt unavailable after approval</option>{selected === 'whatsapp' ? <option value="expired">Expired WhatsApp reply window</option> : <option value="group">Gmail mailing list message</option>}</select></div>
        <div className="form-field"><label htmlFor="sample-knowledge">Knowledge note for the Neutral draft</label><select id="sample-knowledge" value={noteId} onChange={(event) => setNoteId(event.target.value)}><option value="">No knowledge note</option>{publishedNotes.map(({ id, title }) => <option key={id} value={id}>{title}</option>)}</select></div>
        <button className="button primary">Simulate incoming message <Icon name="arrow-right" size={17} /></button>
      </form>
      <section className="panel overview-tip"><h2>Current settings</h2><p><strong>Channel mode</strong><br />{connection?.revoked ? 'Access revoked' : !connection ? 'Not connected' : data.paused ? 'Paused' : connection.autopilot ? 'Autopilot' : 'Manual review'}</p><p><strong>Reply tone</strong><br />{data.behavior.tone}</p><p><strong>Writing voice</strong><br />{data.voice}</p><Link href="/workspace/behavior">Edit AI behavior<Icon name="arrow-right" size={16} /></Link>
        {connection?.revoked ? <Link href={`/workspace/setup?channel=${selected}`}>Reconnect sample channel</Link> : connection && <button className="button secondary" onClick={revokeSampleConnection}>Simulate revoked access</button>}
      </section>
    </div>
    {result && <div className="notice sample-result">
      <p role="status"><strong>{result.status === 'sent' ? 'Autopilot recorded a demo reply.' : 'Sample added to review.'}</strong> {messageHold(result) || result.reviewReason}</p>
      <div className="button-row"><Link href={`/workspace/inbox?status=${result.status}&message=${result.id}`}>Open sample message <Icon name="arrow-right" size={16} /></Link><button className="button secondary" onClick={replay}>Replay sample event</button></div>
      {replayStatus && <p role="status">{replayStatus}</p>}
    </div>}
  </>;
}

export function Activity() {
  const { profile: { data } } = useWorkspace();
  const [channel, setChannel] = useState('all');
  const [open, setOpen] = useState('');
  const events = data.audit.filter((event) => channel === 'all' || event.channel === channel);
  return <>
    <PageHeading title="Activity" description="View decisions, settings changes and demo delivery receipts." />
    <section className="panel activity-panel">
      <div className="activity-filter"><label htmlFor="activity-channel">Channel</label><select id="activity-channel" value={channel} onChange={(event) => setChannel(event.target.value)}><option value="all">All channels</option><option value="gmail">Gmail</option><option value="whatsapp">WhatsApp</option></select></div>
      {events.length ? <ul className="activity-list">{events.map((event) => <li key={event.id}>
        <button aria-expanded={open === event.id} onClick={() => setOpen(open === event.id ? '' : event.id)}><span><strong>{event.label}</strong><small>{event.subject || event.detail || 'Workspace'}</small></span>{event.channel && <ChannelTag channel={event.channel} />}<time dateTime={new Date(event.time).toISOString()}>{new Date(event.time).toLocaleString()}</time><Icon name="chevron" size={16} /></button>
        {open === event.id && <dl className="summary-list">{Object.entries({ Action: event.label, Channel: channels[event.channel]?.label, Mode: event.mode, 'Reply option': event.choice, Variables: event.variables ? Object.entries(event.variables).map(([key, value]) => `${key}: ${value}`).join(', ') : null, Receipt: event.receipt, Detail: event.detail }).filter(([, value]) => value).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>}
      </li>)}</ul> : <Empty title="No activity here yet" icon="ledger"><p>Review a sample message or change a workspace setting to see an event.</p></Empty>}
    </section>
  </>;
}

export function Settings() {
  const { profile, theme, toggleTheme } = useWorkspace();
  return <>
    <PageHeading title="Workspace settings" description="View your demo profile, package and appearance." />
    <div className="settings-aside limited">
      <section className="panel settings-form"><h2>Profile</h2><dl className="summary-list"><div><dt>Display name</dt><dd>{profile.name}</dd></div><div><dt>Demo email</dt><dd>{profile.email}</dd></div></dl></section>
      <section className="panel settings-form"><h2>Package</h2><p>{plans.find(({ id }) => id === profile.data.plan)?.name || 'No package selected'}</p><Link className="button secondary" href="/workspace/plans">Manage package</Link></section>
      <section className="panel settings-form"><h2>Appearance</h2><p>{theme === 'dark' ? 'Dark theme' : 'Light theme'}</p><button className="button secondary" onClick={toggleTheme}>Switch to {theme === 'dark' ? 'light' : 'dark'} theme</button></section>
    </div>
  </>;
}
