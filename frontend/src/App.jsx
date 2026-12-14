import { lazy, Suspense } from "react";
import { Link, NavLink, Route, Routes } from "react-router-dom";
import Landing from "./pages/Landing.jsx";
import Tool from "./pages/Tool.jsx";

// The landing page and the finder ship in the first bundle; other pages load when visited.
const Privacy = lazy(() => import("./pages/Privacy.jsx"));
const Terms = lazy(() => import("./pages/Terms.jsx"));
const Admin = lazy(() => import("./pages/Admin.jsx"));
const AdminStats = lazy(() => import("./pages/AdminStats.jsx"));
const Profile = lazy(() => import("./pages/Profile.jsx"));
const Settings = lazy(() => import("./pages/Settings.jsx"));
const Explore = lazy(() => import("./pages/Explore.jsx"));
const Venue = lazy(() => import("./pages/Venue.jsx"));
const NotFound = lazy(() => import("./pages/NotFound.jsx"));

function PageFallback() {
  return (
    <div className="mx-auto min-h-[100dvh] max-w-3xl px-4 py-14" aria-busy="true" aria-label="Loading page">
      <div className="h-3 w-28 animate-pulse rounded-sm bg-paper-deep" />
      <div className="mt-4 h-8 w-3/4 animate-pulse rounded-sm bg-paper-deep" />
      <div className="mt-4 h-4 w-full animate-pulse rounded-sm bg-paper-deep" />
    </div>
  );
}
import { Button } from "@/components/ui/button.jsx";
import UserMenu from "@/components/UserMenu.jsx";
import { LogoMark } from "@/components/brand/Logo.jsx";
import { SUPPORT_EMAIL } from "@/components/LegalPage.jsx";
import { CurrencySelect } from "@/lib/currency.jsx";

function Header() {
  return (
    <header className="border-b border-rule bg-paper">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-4 py-2 sm:px-5">
        <Link to="/" className="flex min-h-11 items-center gap-2.5" aria-label="Nivaya home">
          <LogoMark className="size-8" />
          <span className="font-serif text-lg font-semibold text-ink max-[420px]:hidden">Nivaya</span>
        </Link>
        <nav aria-label="Main" className="flex items-center gap-0.5 sm:gap-1.5">
          <NavLink
            to="/explore"
            className={({ isActive }) =>
              `flex min-h-11 items-center rounded-md px-2.5 text-sm font-medium underline-offset-[6px] hover:text-ink ${
                isActive ? "text-ink underline decoration-saffron decoration-2" : "text-ink-2"
              }`
            }
          >
            <span className="sm:hidden">Papers</span>
            <span className="hidden sm:inline">Student papers</span>
          </NavLink>
          <Button asChild>
            <Link to="/app">Find a venue</Link>
          </Button>
          <UserMenu />
        </nav>
      </div>
    </header>
  );
}

function Footer() {
  const links = [
    ["/app", "Find a venue"],
    ["/explore", "Student papers"],
    ["/privacy", "Privacy"],
    ["/terms", "Terms"],
  ];
  return (
    <footer className="mt-20 border-t border-ink/80 bg-paper">
      <div className="mx-auto grid max-w-6xl gap-6 px-4 py-8 sm:grid-cols-[1fr_auto] sm:px-5">
        <div className="max-w-md">
          <p className="flex items-center gap-2 font-serif text-base font-semibold text-ink">
            <LogoMark className="size-6" /> Nivaya
          </p>
          <p className="mt-2 text-sm text-ink-3">
            A field guide to publishing for students and early-career researchers, made in India. We show risk
            signals, not verdicts: confirm indexing, fees and deadlines on the venue's own site before you pay
            anything.
          </p>
        </div>
        <nav aria-label="Footer" className="text-sm">
          <ul className="grid grid-cols-2 gap-x-6 sm:grid-cols-1">
            {links.map(([to, label]) => (
              <li key={to}>
                <Link to={to} className="flex min-h-11 items-center text-ink-2 hover:text-ink hover:underline sm:min-h-8">
                  {label}
                </Link>
              </li>
            ))}
            <li className="col-span-2 sm:col-span-1">
              <a
                href={`mailto:${SUPPORT_EMAIL}`}
                className="flex min-h-11 items-center text-ink-2 hover:text-ink hover:underline sm:min-h-8"
              >
                {SUPPORT_EMAIL}
              </a>
            </li>
          </ul>
        </nav>
        <div className="flex flex-wrap items-center justify-between gap-3 sm:col-span-2">
          <p className="text-xs text-ink-3">© {new Date().getFullYear()} nivaya.xyz</p>
          <CurrencySelect id="footer-currency" label="Show fees in" />
        </div>
      </div>
    </footer>
  );
}

export default function App() {
  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2 focus:text-sm focus:text-ink"
      >
        Skip to content
      </a>
      <Header />
      <main id="main" className="flex-1">
        <Suspense fallback={<PageFallback />}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/app" element={<Tool />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route path="/terms" element={<Terms />} />
          <Route path="/admin" element={<Admin />} />
          <Route path="/admin/stats" element={<AdminStats />} />
          <Route path="/u/:username" element={<Profile />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/explore" element={<Explore />} />
          <Route path="/venues/:id" element={<Venue />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
        </Suspense>
      </main>
      <Footer />
    </div>
  );
}
