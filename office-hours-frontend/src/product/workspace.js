'use client';

import { createContext, useContext, useEffect, useState } from 'react';
import { newWorkspace } from './data';

const storageKey = 'office-hours-workspace-v2';
const Workspace = createContext(null);
const initial = { email: '', profiles: {}, theme: 'light' };

export function WorkspaceProvider({ children }) {
  const [state, setState] = useState(initial);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey));
      if (saved?.profiles) setState(saved);
    } catch {
      // A missing or unavailable browser store starts a fresh preview.
    }
    setReady(true);
  }, []);

  useEffect(() => {
    if (!ready) return;
    document.documentElement.dataset.deskTheme = state.theme;
    try {
      localStorage.setItem(storageKey, JSON.stringify(state));
    } catch {
      // The current preview remains usable in memory.
    }
  }, [ready, state]);

  const profile = Object.hasOwn(state.profiles, state.email) ? state.profiles[state.email] : null;

  function enter(name, email, demo = false) {
    setState((current) => {
      if (Object.hasOwn(current.profiles, email)) return { ...current, email };
      const data = newWorkspace(name.split(' ')[0]);
      if (demo) {
        data.plan = 'autopilot';
        data.channels = {
          gmail: { account: 'alex@example.com', autopilot: false },
          whatsapp: { account: '105555001234', autopilot: false },
        };
      }
      return { ...current, email, profiles: { ...current.profiles, [email]: { name, email, data } } };
    });
  }

  function update(updater) {
    setState((current) => {
      if (current.email !== state.email || !Object.hasOwn(current.profiles, current.email)) return current;
      const active = current.profiles[current.email];
      return { ...current, profiles: { ...current.profiles, [current.email]: { ...active, data: updater(active.data) } } };
    });
  }

  return (
    <Workspace.Provider value={{
      ready, profile, enter, update, profiles: state.profiles, theme: state.theme,
      signOut: () => setState((current) => ({ ...current, email: '' })),
      toggleTheme: () => setState((current) => ({ ...current, theme: current.theme === 'dark' ? 'light' : 'dark' })),
    }}>
      {children}
    </Workspace.Provider>
  );
}

export function useWorkspace() {
  return useContext(Workspace);
}
