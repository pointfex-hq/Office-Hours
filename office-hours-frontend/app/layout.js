import '@fontsource-variable/fraunces';
import '@fontsource-variable/fraunces/wght-italic';
import '@fontsource-variable/instrument-sans';
import { WorkspaceProvider } from '../src/product/workspace';
import './styles.css';

export const metadata = {
  title: { default: 'Office Hours — A quieter inbox', template: '%s | Office Hours' },
  description: 'Review, edit and approve replies for Gmail and WhatsApp Business from one desk.',
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <a className="skip-link" href="#main-content">Skip to content</a>
        <WorkspaceProvider>{children}</WorkspaceProvider>
      </body>
    </html>
  );
}
