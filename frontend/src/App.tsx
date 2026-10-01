import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { ErrorBoundary } from "./components/ErrorBoundary";
import SnapshotNotice from "./components/SnapshotNotice";
import Overview from "./pages/Overview";
import Evidence from "./pages/Evidence";
import MetaAnalysis from "./pages/MetaAnalysis";
import Nutrients from "./pages/Nutrients";
import Molecular from "./pages/Molecular";
import Foods from "./pages/Foods";
import Population from "./pages/Population";
import Conclusions from "./pages/Conclusions";

const NAV = [
  ["/", "Overview"],
  ["/evidence", "Evidence"],
  ["/synthesis", "Synthesis"],
  ["/fatty-acids", "Fatty acids"],
  ["/antioxidants", "Antioxidants"],
  ["/molecular", "Molecular"],
  ["/foods", "Food explorer"],
  ["/population", "Population"],
  ["/conclusions", "Conclusions"],
] as const;

export default function App() {
  // Keying the boundary on the path clears a caught error when the reader navigates away,
  // so one broken page does not wedge the whole dashboard until a reload.
  const { pathname } = useLocation();
  return (
    <div className="min-h-screen">
      <a href="#main"
         className="sr-only focus:not-sr-only focus:absolute focus:z-10 focus:m-2 focus:px-3
                    focus:py-2 focus:rounded focus:bg-[var(--color-panel)]
                    focus:outline-2 focus:outline-[var(--color-accent)]">
        Skip to content
      </a>
      <header className="border-b border-[var(--color-line)] bg-[var(--color-panel)]">
        <div className="max-w-[1140px] mx-auto px-6 pt-6 pb-0">
          <div className="flex items-baseline justify-between flex-wrap gap-2">
            <div>
              <div className="text-[15px] font-semibold tracking-tight">
                Nutritional Photoprotection Intelligence
              </div>
              <div className="text-[12.5px] text-[var(--color-muted)]">
                What the human evidence actually says about nutrition and UV resistance
              </div>
            </div>
            <a href="/api/overview"
               className="text-[12px] text-[var(--color-muted)] underline hover:text-[var(--color-accent)]">
              API
            </a>
          </div>
          <nav className="flex gap-1 mt-4 -mb-px overflow-x-auto">
            {NAV.map(([to, label]) => (
              <NavLink key={to} to={to} end={to === "/"}
                className={({ isActive }) =>
                  `px-3 py-2 text-[13.5px] whitespace-nowrap border-b-2 transition-colors ${
                    isActive
                      ? "border-[var(--color-accent)] text-[var(--color-accent)] font-medium"
                      : "border-transparent text-[var(--color-muted)] hover:text-[var(--color-ink)]"
                  }`}>
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      <SnapshotNotice />

      <main id="main" className="max-w-[1140px] mx-auto px-6 py-8">
        <ErrorBoundary key={pathname}>
          <Routes>
            <Route path="/" element={<Overview />} />
            <Route path="/evidence" element={<Evidence />} />
            <Route path="/synthesis" element={<MetaAnalysis />} />
            <Route path="/fatty-acids" element={<Nutrients kind="fatty" />} />
            <Route path="/antioxidants" element={<Nutrients kind="antioxidant" />} />
            <Route path="/molecular" element={<Molecular />} />
            <Route path="/foods" element={<Foods />} />
            <Route path="/population" element={<Population />} />
            <Route path="/conclusions" element={<Conclusions />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </ErrorBoundary>
      </main>

      <footer className="border-t border-[var(--color-line)] mt-16">
        <div className="max-w-[1140px] mx-auto px-6 py-6 text-[12.5px] text-[var(--color-muted)]">
          Generated from the NPI evidence database. Source publications are cited by PMID and
          remain under their own terms. <strong>This is an analysis of scientific evidence and is
          not medical advice.</strong>
        </div>
      </footer>
    </div>
  );
}
