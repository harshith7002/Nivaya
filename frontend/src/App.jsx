import { lazy, Suspense } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import Landing from "./pages/Landing.jsx";
import Tool from "./pages/Tool.jsx";
import Privacy from "./pages/Privacy.jsx";
import Terms from "./pages/Terms.jsx";
import Admin from "./pages/Admin.jsx";
import Profile from "./pages/Profile.jsx";
import Settings from "./pages/Settings.jsx";
import Explore from "./pages/Explore.jsx";
import Venue from "./pages/Venue.jsx";
import { Button } from "@/components/ui/button.jsx";
import UserMenu from "@/components/UserMenu.jsx";
import { LogoMark } from "@/components/brand/Logo.jsx";

// Design-direction mocks for the redesign (Step 2). Dev server only: the DEV check is a build-time
// constant, so production builds drop these imports entirely.
const MockA = import.meta.env.DEV ? lazy(() => import("./mocks/MockA.jsx")) : null;
const MockB = import.meta.env.DEV ? lazy(() => import("./mocks/MockB.jsx")) : null;

function Header() {
  return (
    <header className="border-b border-slate-100">
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 px-4 py-3">
        <Link to="/" className="flex items-center gap-2 font-semibold text-slate-900">
          <LogoMark />
          <span className="max-[400px]:sr-only">Nivaya</span>
        </Link>
        <div className="flex items-center gap-1 sm:gap-2">
          <NavLink
            to="/explore"
            className={({ isActive }) =>
              `rounded-md px-2 py-1.5 text-sm font-medium hover:bg-slate-50 hover:text-slate-900 ${
                isActive ? "text-slate-900" : "text-slate-600"
              }`
            }
          >
            Explore
          </NavLink>
          <Button asChild size="lg">
            <Link to="/app">Find venues</Link>
          </Button>
          <UserMenu />
        </div>
      </div>
    </header>
  );
}

function Footer() {
  return (
    <footer className="mt-16 border-t border-slate-100">
      <div className="mx-auto max-w-5xl px-4 py-6 text-xs text-slate-500">
        <p>
          Nivaya shows risk signals, not verdicts. Always confirm indexing, fees and deadlines on the venue's
          official site.
        </p>
        <nav aria-label="Legal" className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
          <span>© {new Date().getFullYear()} nivaya.xyz</span>
          <Link to="/privacy" className="hover:text-slate-800 hover:underline">
            Privacy
          </Link>
          <Link to="/terms" className="hover:text-slate-800 hover:underline">
            Terms
          </Link>
          <a href="mailto:support@nivaya.xyz" className="hover:text-slate-800 hover:underline">
            support@nivaya.xyz
          </a>
        </nav>
      </div>
    </footer>
  );
}

export default function App() {
  const { pathname } = useLocation();
  if (MockA && pathname.startsWith("/_mock/")) {
    return <Suspense fallback={null}>{pathname === "/_mock/b" ? <MockB /> : <MockA />}</Suspense>;
  }
  return (
    <div className="flex min-h-screen flex-col">
      <Header />
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/app" element={<Tool />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route path="/terms" element={<Terms />} />
          <Route path="/admin" element={<Admin />} />
          <Route path="/u/:username" element={<Profile />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/explore" element={<Explore />} />
          <Route path="/venues/:id" element={<Venue />} />
          <Route
            path="*"
            element={
              <div className="mx-auto max-w-5xl px-4 py-20 text-center">
                <p className="text-slate-600">Page not found.</p>
                <Link to="/" className="mt-3 inline-block text-accent-600 underline">
                  Go home
                </Link>
              </div>
            }
          />
        </Routes>
      </main>
      <Footer />
    </div>
  );
}
