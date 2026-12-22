const THEME_KEY = "office_hours_theme";

const listeners = new Set();

export const store = {
  state: {
    session: { authenticated: false, user: null, expired: false },
    theme: localStorage.getItem(THEME_KEY) || "system",
    globalPaused: false,
    heldCount: null,
    unsavedMessage: null
  },

  subscribe(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },

  set(patch) {
    this.state = { ...this.state, ...patch };
    if (patch.theme !== undefined) {
      localStorage.setItem(THEME_KEY, patch.theme);
      document.documentElement.setAttribute("data-theme", patch.theme);
    }
    listeners.forEach((fn) => fn(this.state));
  }
};

// Apply initial theme immediately
document.documentElement.setAttribute("data-theme", store.state.theme);
