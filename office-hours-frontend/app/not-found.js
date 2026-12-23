import Link from 'next/link';
import { Brand } from '../src/product/ui';

export default function NotFound() {
  return <div className="site-width"><header className="account-brand"><Brand /></header><main id="main-content" className="empty"><h1>Page not found</h1><p>Check the address or return to the Office Hours homepage.</p><Link className="button primary" href="/">Go to homepage</Link></main></div>;
}
