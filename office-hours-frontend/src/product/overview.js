'use client';

import Link from 'next/link';
import { channels, messageHold } from './data';
import { ChannelTag, Empty, Icon, PageHeading } from './ui';
import { useWorkspace } from './workspace';

export function Overview() {
  const { profile: { name, data } } = useWorkspace();
  const pending = data.messages.filter(({ status }) => status === 'review');
  const sent = data.messages.filter(({ status }) => status === 'sent');
  const active = Object.values(data.channels).filter((channel) => !channel.revoked).length;
  const needsSetup = !data.plan || !active;

  return <>
    <PageHeading title={`Welcome, ${name.split(' ')[0]}.`} description="Review incoming messages and manage how replies go out."><Link className="button primary" href={!data.plan ? '/workspace/plans' : !active ? '/workspace/channels' : '/workspace/inbox'}>{needsSetup ? 'Set up your desk' : 'Open review inbox'}<Icon name="arrow-right" size={18} /></Link></PageHeading>
    {needsSetup && <div className="notice setup-notice"><Icon name="link" size={18} /><span>{data.plan ? 'Your package is ready. Connect a sample channel to start.' : 'Choose a package to connect your first sample channel.'}</span><Link href={data.plan ? '/workspace/setup' : '/workspace/plans'}>{data.plan ? 'Connect a channel' : 'Choose a package'}</Link></div>}
    <div className="metrics" aria-label="Workspace summary">
      <Link href="/workspace/inbox"><span><Icon name="inbox" size={18} /> In review</span><strong>{pending.length}</strong></Link>
      <Link href="/workspace/inbox?status=sent"><span><Icon name="check" size={18} /> Sent in demo</span><strong>{sent.length}</strong></Link>
      <Link href="/workspace/channels"><span><Icon name="link" size={18} /> Connected channels</span><strong>{active}<small> / 2</small></strong></Link>
    </div>
    <div className="overview-grid">
      <section className="panel list-panel"><header className="split-line"><h2>Up for review</h2><Link href="/workspace/inbox">View inbox <Icon name="arrow-right" size={16} /></Link></header>
        {pending.length ? <ul className="overview-list">{pending.slice(0, 5).map((message) => <li key={message.id}><Link href={`/workspace/inbox?message=${message.id}`}><ChannelTag channel={message.channel} /><span><strong>{message.subject}</strong><small>{message.name}{messageHold(message) ? ' · On hold' : ''}</small></span><Icon name="chevron" size={17} /></Link></li>)}</ul> : <Empty title="You’re caught up"><p>New sample messages will appear here.</p></Empty>}
      </section>
      <div className="overview-aside">
        <section className="panel list-panel"><header className="split-line"><h2>Channels</h2><Link href="/workspace/channels">Manage</Link></header><ul className="channel-summary">{Object.entries(channels).map(([key, channel]) => {
          const connection = data.channels[key];
          const status = connection?.revoked ? 'Reconnect' : connection ? connection.autopilot ? 'Autopilot' : 'Manual review' : 'Not connected';
          return <li key={key}><span><Icon name={key === 'gmail' ? 'mail' : 'chat'} size={18} />{channel.label}</span><span className={`status ${connection && !connection.revoked ? 'ok' : ''}`}>{status}</span></li>;
        })}</ul></section>
        <section className="panel overview-tip"><Icon name="feather" size={22} /><h2>Replies in your voice</h2><p>Set the tone, add facts and choose the topics that need your attention.</p><Link href="/workspace/behavior">Edit AI behavior <Icon name="arrow-right" size={16} /></Link></section>
      </div>
    </div>
  </>;
}
