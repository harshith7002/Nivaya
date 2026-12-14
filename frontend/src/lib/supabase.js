const url = import.meta.env.VITE_SUPABASE_URL;
const anonKey = import.meta.env.VITE_SUPABASE_ANON_KEY;

// Used only for Google sign-in. All data reads/writes go through the Flask API,
// and Row Level Security blocks this key from every table.
export const authEnabled = Boolean(url && anonKey);

// supabase-js is loaded on demand (after first paint) to keep it out of the first bundle.
let clientPromise = null;
export function getSupabase() {
  if (!authEnabled) return Promise.resolve(null);
  clientPromise ??= import("@supabase/supabase-js").then(({ createClient }) =>
    createClient(url, anonKey, {
      auth: { flowType: "pkce", persistSession: true, autoRefreshToken: true, detectSessionInUrl: true },
    })
  );
  return clientPromise;
}
