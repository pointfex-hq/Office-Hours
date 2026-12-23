import { WorkspaceShell } from '../../src/product/workspace-shell';

export const metadata = { title: 'Workspace', robots: { index: false, follow: false } };

export default function Layout({ children }) {
  return <WorkspaceShell>{children}</WorkspaceShell>;
}
