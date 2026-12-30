import { StrictMode } from "react"
import { createRoot } from "react-dom/client"

import "./index.css"
import App from "./App.tsx"
import { ThemeProvider } from "@/components/theme-provider.tsx"

const mountNode = document.getElementById("app-root")
if (!mountNode) {
  throw new Error('Office Hours root element "#app-root" was not found.')
}

createRoot(mountNode).render(
  <StrictMode>
    <ThemeProvider>
      <App />
    </ThemeProvider>
  </StrictMode>
)
