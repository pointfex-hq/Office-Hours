import Link from 'next/link';
import { Brand, ChannelTag, Icon } from '../src/product/ui';
import { plans } from '../src/product/data';
import { LandingPreview } from '../src/product/landing-preview';

const workflow = [
  { icon: 'link', title: 'Connect your channels', text: 'Follow the setup guide for Gmail or WhatsApp Business.' },
  { icon: 'layers', title: 'Pick a reply', text: 'Choose Accept, Reject or Neutral, then edit the details in your own words.' },
  { icon: 'bolt', title: 'Decide who sends', text: 'Review replies yourself or turn on Autopilot for routine messages.' },
];

export default function Landing() {
  return (
    <div className="public-site">
      <header className="public-header">
        <div className="site-width header-inner">
          <Brand />
          <nav aria-label="Main navigation"><a href="#workflow">How it works</a><a href="#plans">Plans</a><a href="#questions">FAQ</a></nav>
          <div className="header-actions"><Link className="signin-link" href="/sign-in">Sign in</Link><Link className="button primary header-cta" href="/sign-up">Get started <Icon name="arrowUp" size={16} /></Link></div>
        </div>
      </header>
      <main id="main-content">
        <section className="site-width hero">
          <div className="hero-copy">
            <div className="hero-channels"><ChannelTag channel="gmail" /><span className="channel-divider" /><ChannelTag channel="whatsapp" /></div>
            <h1>A quieter inbox.<br /><em>A better reply.</em></h1>
            <p>Manage Gmail and WhatsApp Business from one desk. Get three drafts for each message, make one your own, and decide when to send it.</p>
            <div className="hero-actions"><Link className="button primary" href="/sign-in?demo=1">Explore the demo <Icon name="arrow-right" size={18} /></Link><a className="button plain" href="#plans">Compare plans</a></div>
          </div>
          <LandingPreview />
        </section>
        <section className="site-width workflow" id="workflow">
          <div className="section-intro"><h2>From incoming to answered.</h2><p>You decide how each channel handles its replies.</p></div>
          <div className="workflow-grid">{workflow.map(({ icon, title, text }) => <article key={title}><div className="workflow-icon"><Icon name={icon} size={23} /></div><h3>{title}</h3><p>{text}</p></article>)}</div>
        </section>
        <section className="site-width marketing-plans" id="plans">
          <div className="section-intro"><h2>Choose your workspace.</h2><p>Try any package in the demo, with sample messages and connections.</p></div>
          <div className="plan-grid">{plans.map((plan) => <article className={`plan-card ${plan.id === 'duo' ? 'featured' : ''}`} key={plan.id}>
            <h3>{plan.name}</h3><p>{plan.description}</p><ul><li><Icon name="check" size={17} />{plan.limits}</li><li><Icon name="check" size={17} />Three editable replies</li><li><Icon name="check" size={17} />{plan.autopilot ? 'Per-channel Autopilot' : 'Manual review'}</li></ul>
            <Link className={`button ${plan.id === 'duo' ? 'primary' : 'secondary'}`} href={`/sign-up?plan=${plan.id}`}>Choose {plan.name}<Icon name="arrow-right" size={17} /></Link>
          </article>)}</div>
        </section>
        <section className="site-width faq" id="questions">
          <div className="section-intro"><h2>Good to know.</h2></div>
          <div className="faq-list">
            <details><summary>Can I edit the reply before sending it?</summary><p>Yes. Choose a draft, fill in the highlighted variables, and edit the full text before approving it.</p></details>
            <details><summary>Can I use one channel at a time?</summary><p>Yes. You can start with Gmail or WhatsApp Business and add a second channel on a two-channel package.</p></details>
            <details><summary>When does a WhatsApp reply need a handoff?</summary><p>When the 24-hour reply window closes, the desk holds the free-form reply. You can hand it off or wait for a new inbound message.</p></details>
            <details><summary>What happens when I try the demo?</summary><p>You can walk through setup, edit drafts and simulate sending with sample data. Demo changes are saved in this browser.</p></details>
          </div>
        </section>
      </main>
      <footer className="public-footer"><div className="site-width"><Brand /><p>Gmail and WhatsApp Business, one desk.</p><a href="#workflow">How it works <Icon name="arrowUp" size={15} /></a></div></footer>
    </div>
  );
}
