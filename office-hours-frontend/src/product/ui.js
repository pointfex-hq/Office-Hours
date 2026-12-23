import Link from 'next/link';
import sprite from '../assets/icons.svg';

const additionalIcons = {
  close: 'M6 6l12 12M18 6L6 18',
  dash: 'M5 12h14',
  link: 'M10 13a4 4 0 0 0 6 .5l4-4a4 4 0 0 0-5.5-5.5l-2.2 2.2M14 11a4 4 0 0 0-6-.5l-4 4a4 4 0 0 0 5.5 5.5l2.2-2.2',
  inbox: 'M5 4h14l3 11v5H2v-5L5 4Zm-3 11h6l2 2h4l2-2h6',
  arrowUp: 'M6 18 18 6M8 6h10v10',
  arrowLeft: 'M20 12H4m7-7-7 7 7 7',
  layers: 'm12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5m-18 4 9 5 9-5',
  plus: 'M12 5v14M5 12h14',
  search: 'M20 20l-4-4m2-5a7 7 0 1 1-14 0 7 7 0 0 1 14 0Z',
  bolt: 'm13 2-8 12h6l-1 8 9-12h-6l1-8Z',
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  menu: 'M4 6h16M4 12h16M4 18h16',
  chevron: 'm9 6 6 6-6 6',
  token: 'm12 2 9 5v10l-9 5-9-5V7l9-5Zm-4 8 4-2 4 2v4l-4 2-4-2v-4Z',
};

export function Icon({ name, size = 20, className }) {
  const path = additionalIcons[name];
  return (
    <svg aria-hidden="true" focusable="false" className={className} width={size} height={size} viewBox="0 0 24 24">
      {path ? <path d={path} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /> : <use href={`${sprite.src}#icon-${name}`} />}
    </svg>
  );
}

export function Brand() {
  return <Link className="brand" href="/" aria-label="Office Hours home"><span className="brand-mark"><Icon name="mail" size={19} /></span><span>Office Hours<span className="brand-period">.</span></span></Link>;
}

export function ChannelTag({ channel }) {
  return <span className={`channel-tag ${channel}`}><Icon name={channel === 'gmail' ? 'mail' : 'chat'} size={15} /> {channel === 'gmail' ? 'Gmail' : 'WhatsApp'}</span>;
}

export function PageHeading({ title, description, children }) {
  return <header className="page-heading"><div><h1>{title}</h1>{description && <p>{description}</p>}</div>{children && <div className="heading-actions">{children}</div>}</header>;
}

export function Empty({ title, children, icon = 'inbox' }) {
  return <div className="empty"><Icon name={icon} size={27} /><h2>{title}</h2>{children}</div>;
}
