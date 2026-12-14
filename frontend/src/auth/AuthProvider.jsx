import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { authEnabled, getSupabase } from "@/lib/supabase.js";
import { getMe } from "@/api.js";

const AuthContext = createContext(null);

// supabase-js keeps the session if its logout request fails (e.g. offline), so a reload
// would sign the user back in. Remove its stored session keys directly in that case.
function clearStoredSession() {
  try {
    Object.keys(localStorage)
      .filter((k) => /^sb-.+-auth-token(-code-verifier)?$/.test(k))
      .forEach((k) => localStorage.removeItem(k));
  } catch {
    /* storage unavailable */
  }
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(authEnabled);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!authEnabled) return undefined;
    let alive = true;
    let subscription = null;
    getSupabase()
      .then((supabase) => {
        if (!alive) return;
        supabase.auth.getSession().then(({ data }) => {
          if (!alive) return;
          setSession(data.session);
          setLoading(false);
        });
        subscription = supabase.auth.onAuthStateChange((_event, s) => alive && setSession(s)).data.subscription;
      })
      .catch(() => alive && setLoading(false)); // chunk failed to load (offline): treat as signed out
    return () => {
      alive = false;
      subscription?.unsubscribe();
    };
  }, []);

  // Load (and on first sign-in, create) the profile from our backend.
  useEffect(() => {
    if (!session) {
      setProfile(null);
      return;
    }
    let cancelled = false;
    getMe(session.access_token)
      .then((d) => !cancelled && (setProfile(d.profile), setError("")))
      .catch((e) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [session?.access_token]);

  const signIn = useCallback(async () => {
    const supabase = await getSupabase();
    if (!supabase) return;
    setError("");
    const { error: e } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: window.location.origin + window.location.pathname },
    });
    if (e) setError(e.message);
  }, []);

  const signOut = useCallback(async () => {
    const supabase = await getSupabase().catch(() => null);
    if (supabase) {
      // Revoke server-side; if Supabase is unreachable, still clear this browser's session.
      const { error: e } = await supabase.auth.signOut().catch((err) => ({ error: err }));
      if (e) clearStoredSession();
    }
    setSession(null);
  }, []);

  const value = {
    enabled: authEnabled,
    loading,
    session,
    user: session?.user ?? null,
    token: session?.access_token ?? null,
    profile,
    setProfile, // after PATCH /api/me, so the header menu and pages see the new username at once
    error,
    signIn,
    signOut,
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
