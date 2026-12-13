import { Link, Route, Routes } from "react-router-dom";
import Landing from "./pages/Landing.jsx";
import Tool from "./pages/Tool.jsx";
import { Button } from "@/components/ui/button.jsx";
import UserMenu from "@/components/UserMenu.jsx";

function Header() {
  return (
    <header className="border-b border-slate-100">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
        <Link to="/" className="flex items-center gap-2 font-semibold text-slate-900">
          <img src="/favicon.svg" alt="" className="h-7 w-7" />
          Nivaya
        </Link>
        <div className="flex items-center gap-2">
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
        Nivaya shows risk signals, not verdicts. Always confirm indexing, fees and deadlines on the venue's
        official site. © {new Date().getFullYear()} nivaya.xyz
      </div>
    </footer>
  );
}

export default function App() {
  return (
    <div className="flex min-h-screen flex-col">
      <Header />
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/app" element={<Tool />} />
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
