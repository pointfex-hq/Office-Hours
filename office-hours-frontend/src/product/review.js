'use client';

import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { hoursLeft, logEvent, messageHold, previewReply, replyTypes, replyVariables } from './data';
import { ChannelTag, Empty, Icon, PageHeading } from './ui';
import { useWorkspace } from './workspace';

export function ReviewQueue() {
  const { profile: { data } } = useWorkspace();
  const query = useSearchParams();
  const [status, setStatus] = useState(query.get('status') === 'sent' ? 'sent' : 'review');
  const [channel, setChannel] = useState('all');
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState(query.get('message') || '');
  const [mobileDetail, setMobileDetail] = useState(Boolean(query.get('message')));
  const [now, setNow] = useState(() => Date.now());
  const listRef = useRef(null);
  const detailRef = useRef(null);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 15000);
    return () => clearInterval(timer);
  }, []);

  const searchTerm = search.trim().toLowerCase();
  const messages = data.messages.filter((message) => (status === 'all' || message.status === status)
    && (channel === 'all' || message.channel === channel)
    && `${message.subject} ${message.name}`.toLowerCase().includes(searchTerm));
  const active = messages.find(({ id }) => id === selected) || messages[0];

  function changeFilter(setFilter, value) {
    setFilter(value);
    setSelected('');
    setMobileDetail(false);
  }

  function openMessage(id) {
    setSelected(id);
    setMobileDetail(true);
    if (window.matchMedia('(max-width: 760px)').matches) {
      requestAnimationFrame(() => detailRef.current?.focus());
    }
  }

  return <>
    <PageHeading title="Review inbox" description="Choose a message to compare, edit and approve a reply."><Link className="button secondary" href="/workspace/preview">Try a sample message <Icon name="arrowUp" size={16} /></Link></PageHeading>
    <div className={`review-layout ${mobileDetail && active ? 'detail-open' : ''}`}>
      <section className="panel queue" aria-label="Messages">
        <div className="queue-filters">
          <label className="search-box"><Icon name="search" size={18} /><span className="sr-only">Search messages</span><input type="search" value={search} onChange={(event) => changeFilter(setSearch, event.target.value)} placeholder="Search messages" /></label>
          <div className="filter-row">
            <label><span className="sr-only">Message status</span><select value={status} onChange={(event) => changeFilter(setStatus, event.target.value)}><option value="review">In review</option><option value="sent">Sent</option><option value="unknown">Delivery unknown</option><option value="handoff">Handed off</option><option value="all">All statuses</option></select></label>
            <label><span className="sr-only">Message channel</span><select value={channel} onChange={(event) => changeFilter(setChannel, event.target.value)}><option value="all">All channels</option><option value="gmail">Gmail</option><option value="whatsapp">WhatsApp</option></select></label>
          </div>
        </div>
        <ul className="message-list" ref={listRef}>{messages.map((message) => <li key={message.id}>
          <button type="button" aria-pressed={active?.id === message.id} onClick={() => openMessage(message.id)}>
            <span className="split-line"><ChannelTag channel={message.channel} /><small>{message.status === 'review' ? messageHold(message, now) ? 'On hold' : 'In review' : deliveryLabels[message.status]}</small></span>
            <strong>{message.subject}</strong><span className="sender-name">{message.name}</span>
          </button>
        </li>)}</ul>
        {!messages.length && <Empty title="No matching messages"><p>Change the filters or try another search.</p></Empty>}
      </section>
      <section className="panel review-panel" aria-label="Message and reply editor" tabIndex={-1} ref={detailRef}>
        {active ? <MessageDetail key={active.id} message={active} now={now} onDecision={(nextStatus) => {
          setSelected(active.id);
          setStatus(nextStatus);
        }} onBack={() => {
          setMobileDetail(false);
          requestAnimationFrame(() => listRef.current?.querySelector('[aria-pressed="true"]')?.focus());
        }} /> : <Empty title="Select a message"><p>Matching messages appear in the inbox list.</p></Empty>}
      </section>
    </div>
  </>;
}

const deliveryLabels = { sent: 'Sent', unknown: 'Delivery unknown', handoff: 'Handed off' };

function MessageDetail({ message, now, onBack, onDecision }) {
  const { profile: { data }, update } = useWorkspace();
  const saved = message.edit || {};
  const [choice, setChoice] = useState(saved.choice || 'accept');
  const [variables, setVariables] = useState(saved.variables || message.variables);
  const [edits, setEdits] = useState(saved.edits || {});
  const [notice, setNotice] = useState('');
  const dialog = useRef(null);
  const choiceLabel = replyTypes.find(({ id }) => id === choice).label;
  const currentTemplate = edits[choice] ?? message.options[choice];
  const rendered = previewReply(currentTemplate, variables);
  const unresolved = replyVariables(rendered);
  const hold = messageHold(message, now);
  const connection = data.channels[message.channel];
  const block = hold || (data.paused ? 'Sending is paused for this workspace.' : !connection || connection.revoked ? 'Connect this channel to simulate sending.' : '');
  const windowLeft = Math.max(0, hoursLeft(message, now));

  function save() {
    update((current) => logEvent({
      ...current, messages: current.messages.map((item) => item.id === message.id && item.status === 'review'
        ? { ...item, edit: { choice, variables, edits } } : item),
    }, 'Draft saved', { channel: message.channel, subject: message.subject, choice, variables }));
    setNotice('Draft saved in this browser.');
  }

  function decide(status) {
    dialog.current?.close();
    if (status === 'sent' && (block || messageHold(message) || !rendered.trim() || unresolved.length)) return;
    const receipt = `demo-${crypto.randomUUID().slice(0, 8)}`;
    const finalStatus = status === 'sent' && message.simulateMissingReceipt ? 'unknown' : status;
    const deliveryLabel = finalStatus === 'unknown' ? 'Delivery unknown' : status === 'sent' ? 'Reply sent in demo' : 'Handed off for human review';
    update((current) => {
      const latest = current.messages.find(({ id }) => id === message.id);
      const latestConnection = current.channels[message.channel];
      if (!latest || latest.status !== 'review') return current;
      if (status === 'sent' && (current.paused || !latestConnection || latestConnection.revoked || messageHold(latest))) return current;
      const result = status === 'sent' ? { mode: 'Manual', choice, variables, reply: rendered, receipt: finalStatus === 'unknown' ? null : receipt } : { mode: 'Human review' };
      const messages = current.messages.map((item) => item.id === latest.id ? { ...item, status: finalStatus, result } : item);
      return logEvent({ ...current, messages }, deliveryLabel, {
        channel: message.channel, subject: message.subject, detail: status === 'sent' ? `${choiceLabel} · Manual` : 'Manual handoff', ...result,
      });
    });
    onDecision(finalStatus);
    setNotice(finalStatus === 'unknown' ? 'The demo did not receive a delivery receipt.' : status === 'sent' ? 'Reply recorded as sent in this demo.' : 'Message handed off for human review.');
  }

  return <article className="message-detail">
    <button className="button plain mobile-back" onClick={onBack}><Icon name="arrowLeft" size={17} />Back to messages</button>
    <header><div className="split-line"><ChannelTag channel={message.channel} />{message.channel === 'whatsapp' && <span className={`status ${windowLeft ? 'ok' : 'warn'}`}><Icon name="clock" size={15} />{windowLeft ? `${Math.ceil(windowLeft)}h left` : 'Window expired'}</span>}</div>
      <h2>{message.subject}</h2><p><strong>{message.name}</strong> <span>{message.sender}</span></p>
    </header>
    <div className="incoming-copy">{message.body}</div>
    {message.evidence?.length > 0 && <details className="evidence"><summary>Knowledge used in this draft</summary>{message.evidence.map(({ sectionId, title, excerpt }) => <div key={sectionId}><strong>{title}</strong><p>{excerpt}</p></div>)}</details>}

    {message.status !== 'review' ? <div className={`notice ${message.status === 'unknown' ? 'warning' : ''}`}><strong>{message.status === 'sent' ? 'Sent in demo' : deliveryLabels[message.status]}</strong>{message.status === 'unknown' && <p>Check the original conversation to confirm delivery before taking action.</p>}{message.result?.reply && <p className="reply-text">{message.result.reply}</p>}{message.result?.receipt && <small>Receipt {message.result.receipt}</small>}</div> : <>
      {block && <p className="notice warning">{block} {(!connection || connection.revoked) && <Link href="/workspace/channels">Manage channels</Link>}</p>}
      {!block && message.reviewReason && <p className="notice">{message.reviewReason}</p>}
      <div className="draft-editor">
        <h3>Reply drafts</h3>
        <fieldset className="reply-options"><legend className="sr-only">Reply option</legend>{replyTypes.map(({ id, label, icon, description }) => <label key={id} title={description} className={choice === id ? 'selected' : ''}><input type="radio" name="review-reply" checked={choice === id} onChange={() => { setChoice(id); setNotice(''); }} /><Icon name={icon} size={16} />{label}</label>)}</fieldset>
        {replyVariables(currentTemplate).length > 0 && <fieldset className="variables"><legend>Editable variables</legend>{replyVariables(currentTemplate).map((key) => <label key={key}>{key}<input value={variables[key] ?? ''} onChange={(event) => { const value = event.target.value; setVariables((values) => ({ ...values, [key]: value })); setNotice(''); }} /></label>)}</fieldset>}
        <label className="reply-edit">Reply text<textarea rows={6} value={currentTemplate} onChange={(event) => { const value = event.target.value; setEdits((previous) => ({ ...previous, [choice]: value })); setNotice(''); }} /></label>
        <details className="evidence"><summary>Preview reply</summary><p className="reply-text">{rendered}</p></details>
        <div className="button-row review-actions"><button className="button primary" disabled={Boolean(block || !rendered.trim() || unresolved.length || replyVariables(currentTemplate).some((key) => !variables[key]?.trim()))} onClick={() => dialog.current.showModal()}>Approve & send <Icon name="arrow-right" size={17} /></button><button className="button secondary" onClick={save}>Save draft</button><button className="button plain" onClick={() => decide('handoff')}>Hand off</button></div>
      </div>
    </>}
    <p className="feedback" role="status">{notice}</p>
    <dialog ref={dialog} aria-labelledby="approval-title" className="approval-dialog">
      <h2 id="approval-title">Approve this demo reply?</h2><p>The reply will be recorded under the original conversation in this preview.</p><div className="reply-text dialog-preview">{rendered}</div>
      <div className="button-row"><button className="button secondary" onClick={() => dialog.current.close()} autoFocus>Cancel</button><button className="button primary" onClick={() => decide('sent')}>Send demo reply</button></div>
    </dialog>
  </article>;
}
