import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import {
  LOCAL_TOKEN_STORAGE_KEY,
  fetchLocalMe,
  fetchPeriodLogs,
  fetchProfile,
  localLogin,
  localRegister,
  logPeriod,
  setActiveAccessToken,
  setUnauthorizedHandler,
  updateProfile,
} from '../lib/api';
import { isSupabaseConfigured, supabase } from '../lib/supabase';

export interface AuthUser {
  id: string;
  email: string;
  fullName: string;
}

interface RegisterParams {
  fullName: string;
  email: string;
  password: string;
  lastPeriodDate?: string;
  cycleLength?: number;
}

interface SignUpResult {
  error: string | null;
  requiresEmailConfirmation?: boolean;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  authMode: 'supabase' | 'local';
  sessionNotice: string | null;
  clearSessionNotice: () => void;
  signIn: (email: string, password: string) => Promise<{ error: string | null }>;
  signUp: (params: RegisterParams) => Promise<SignUpResult>;
  signOut: () => Promise<void>;
  refreshUserDisplayName: (fullName: string) => void;
}

const PENDING_ONBOARDING_KEY = 'periodbio_pending_onboarding';
export const ONBOARDING_APPLIED_EVENT = 'periodbio:onboarding-applied';

const AuthContext = createContext<AuthContextValue | null>(null);

function extractAuthUser(u: {
  id: string;
  email?: string;
  user_metadata?: Record<string, unknown>;
}): AuthUser {
  const email = u.email ?? '';
  const fallbackName =
    (u.user_metadata?.full_name as string | undefined) || email.split('@')[0] || 'Member';
  return { id: u.id, email, fullName: fallbackName };
}

async function applyPendingOnboardingIfAny(email: string): Promise<boolean> {
  try {
    const raw = localStorage.getItem(PENDING_ONBOARDING_KEY);
    if (!raw) return false;
    const pending = JSON.parse(raw) as {
      email?: string;
      fullName?: string;
      cycleLength?: number;
      lastPeriodDate?: string;
    };
    if (pending.email?.toLowerCase() !== email.toLowerCase()) return false;

    let applied = false;
    if (pending.fullName || pending.cycleLength) {
      await updateProfile({
        full_name: pending.fullName || undefined,
        default_cycle_length: pending.cycleLength || undefined,
      }).catch(() => undefined);
      applied = true;
    }
    if (pending.lastPeriodDate) {
      const existingPeriods = await fetchPeriodLogs().catch(() => []);
      if (existingPeriods.length === 0) {
        await logPeriod({ start_date: pending.lastPeriodDate }).catch(() => undefined);
        applied = true;
      }
    }
    localStorage.removeItem(PENDING_ONBOARDING_KEY);
    return applied;
  } catch {
    localStorage.removeItem(PENDING_ONBOARDING_KEY);
    return false;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);
  const authMode: 'supabase' | 'local' = isSupabaseConfigured ? 'supabase' : 'local';

  // Track voluntary sign-out vs. unexpected session expiry/revocation cleanly
  const manualSignOutRef = useRef(false);
  const wasAuthenticatedRef = useRef(false);
  const sessionExpiryHandlingRef = useRef(false);

  const clearSessionNotice = useCallback(() => setSessionNotice(null), []);

  // Register global 401 handler from api.ts (invoked only after token refresh fails or retry returns 401)
  useEffect(() => {
    setUnauthorizedHandler((reason) => {
      if (sessionExpiryHandlingRef.current) return;
      sessionExpiryHandlingRef.current = true;
      manualSignOutRef.current = true;
      wasAuthenticatedRef.current = false;

      setActiveAccessToken(null);
      try {
        localStorage.removeItem(LOCAL_TOKEN_STORAGE_KEY);
      } catch {
        // Ignore storage errors
      }
      setUser(null);
      setSessionNotice(reason);

      if (supabase) {
        supabase.auth
          .signOut({ scope: 'local' })
          .catch(() => undefined)
          .finally(() => {
            sessionExpiryHandlingRef.current = false;
          });
      } else {
        sessionExpiryHandlingRef.current = false;
      }
    });

    return () => {
      setUnauthorizedHandler(null);
    };
  }, []);

  // 1. Initialize auth session WITHOUT calling API endpoints inside Supabase's auth lock.
  useEffect(() => {
    let mounted = true;
    const failsafeTimer = window.setTimeout(() => {
      if (mounted) setLoading(false);
    }, 6000);

    if (supabase) {
      supabase.auth
        .getSession()
        .then(({ data, error }) => {
          if (!mounted) return;
          if (error) {
            setActiveAccessToken(null);
            setUser(null);
            wasAuthenticatedRef.current = false;
            return;
          }
          const session = data.session;
          setActiveAccessToken(session?.access_token ?? null);
          if (session?.user) {
            wasAuthenticatedRef.current = true;
            setUser(extractAuthUser(session.user));
          } else {
            wasAuthenticatedRef.current = false;
            setUser(null);
          }
        })
        .catch(() => {
          if (!mounted) return;
          setActiveAccessToken(null);
          wasAuthenticatedRef.current = false;
          setUser(null);
        })
        .finally(() => {
          window.clearTimeout(failsafeTimer);
          if (mounted) setLoading(false);
        });

      // Keep callback strictly synchronous to prevent supabase-js v2 lock deadlocks!
      const {
        data: { subscription },
      } = supabase.auth.onAuthStateChange((event, nextSession) => {
        if (!mounted) return;
        setActiveAccessToken(nextSession?.access_token ?? null);
        if (nextSession?.user) {
          wasAuthenticatedRef.current = true;
          manualSignOutRef.current = false;
          setSessionNotice(null);
          setUser(extractAuthUser(nextSession.user));
        } else {
          if (event === 'SIGNED_OUT' && wasAuthenticatedRef.current && !manualSignOutRef.current) {
            setSessionNotice('Your session has expired or was signed out. Please sign in again.');
          }
          wasAuthenticatedRef.current = false;
          manualSignOutRef.current = false;
          setUser(null);
        }
        setLoading(false);
      });

      return () => {
        mounted = false;
        window.clearTimeout(failsafeTimer);
        subscription.unsubscribe();
      };
    }

    // Local development JWT restoration
    const savedToken = localStorage.getItem(LOCAL_TOKEN_STORAGE_KEY);
    if (!savedToken) {
      window.clearTimeout(failsafeTimer);
      setLoading(false);
      return;
    }

    setActiveAccessToken(savedToken);
    fetchLocalMe(savedToken)
      .then((me) => {
        if (mounted) {
          wasAuthenticatedRef.current = true;
          setUser({ id: me.user_id, email: me.email, fullName: me.full_name });
        }
      })
      .catch(() => {
        localStorage.removeItem(LOCAL_TOKEN_STORAGE_KEY);
        setActiveAccessToken(null);
        wasAuthenticatedRef.current = false;
        if (mounted) setUser(null);
      })
      .finally(() => {
        window.clearTimeout(failsafeTimer);
        if (mounted) setLoading(false);
      });

    return () => {
      mounted = false;
      window.clearTimeout(failsafeTimer);
    };
  }, []);

  // 1b. Revalidate authentication whenever a frozen page is restored from browser bfcache.
  useEffect(() => {
    let mounted = true;
    let requestSeq = 0;
    let failsafeTimer: number | null = null;

    const clearFailsafe = () => {
      if (failsafeTimer !== null) {
        window.clearTimeout(failsafeTimer);
        failsafeTimer = null;
      }
    };

    const clearAuthState = () => {
      setActiveAccessToken(null);
      wasAuthenticatedRef.current = false;
      manualSignOutRef.current = false;
      setUser(null);
    };

    const handlePageShow = (event: PageTransitionEvent) => {
      if (!event.persisted || !mounted) return;

      const seq = ++requestSeq;
      clearFailsafe();
      // Immediately drop any frozen in-memory bearer token so stale credentials cannot be reused.
      setActiveAccessToken(null);

      if (supabase) {
        // Mask cached protected views until Supabase session revalidation resolves.
        setLoading(true);
        failsafeTimer = window.setTimeout(() => {
          if (mounted && seq === requestSeq) {
            clearAuthState();
            setLoading(false);
          }
        }, 6000);

        supabase.auth
          .getSession()
          .then(({ data, error }) => {
            if (!mounted || seq !== requestSeq) return;
            if (error || !data.session?.user) {
              clearAuthState();
              return;
            }
            setActiveAccessToken(data.session.access_token);
            wasAuthenticatedRef.current = true;
            manualSignOutRef.current = false;
            setUser(extractAuthUser(data.session.user));
          })
          .catch(() => {
            if (!mounted || seq !== requestSeq) return;
            clearAuthState();
          })
          .finally(() => {
            if (seq === requestSeq) {
              clearFailsafe();
              if (mounted) setLoading(false);
            }
          });
        return;
      }

      // Local JWT mode: synchronously check storage first so signed-out views unmount immediately.
      let savedToken: string | null = null;
      try {
        savedToken = localStorage.getItem(LOCAL_TOKEN_STORAGE_KEY);
      } catch {
        savedToken = null;
      }

      if (!savedToken) {
        clearAuthState();
        setLoading(false);
        return;
      }

      setLoading(true);
      failsafeTimer = window.setTimeout(() => {
        if (mounted && seq === requestSeq) {
          clearAuthState();
          setLoading(false);
        }
      }, 6000);

      fetchLocalMe(savedToken)
        .then((me) => {
          if (!mounted || seq !== requestSeq) return;
          setActiveAccessToken(savedToken);
          wasAuthenticatedRef.current = true;
          manualSignOutRef.current = false;
          setUser({ id: me.user_id, email: me.email, fullName: me.full_name });
        })
        .catch(() => {
          if (!mounted || seq !== requestSeq) return;
          try {
            localStorage.removeItem(LOCAL_TOKEN_STORAGE_KEY);
          } catch {
            // Ignore storage errors
          }
          clearAuthState();
        })
        .finally(() => {
          if (seq === requestSeq) {
            clearFailsafe();
            if (mounted) setLoading(false);
          }
        });
    };

    window.addEventListener('pageshow', handlePageShow);
    return () => {
      mounted = false;
      requestSeq += 1;
      clearFailsafe();
      window.removeEventListener('pageshow', handlePageShow);
    };
  }, []);

  // 2. Non-blocking background profile hydration & pending onboarding after sign-in.
  useEffect(() => {
    if (!supabase || !user?.id) return;
    let active = true;

    (async () => {
      const onboardingApplied = await applyPendingOnboardingIfAny(user.email);
      if (onboardingApplied && active) {
        window.dispatchEvent(new Event(ONBOARDING_APPLIED_EVENT));
      }
      try {
        const prof = await fetchProfile();
        if (active && prof.full_name && prof.full_name !== user.fullName) {
          setUser((prev) => (prev && prev.id === user.id ? { ...prev, fullName: prof.full_name } : prev));
        }
      } catch {
        // Non-fatal: dashboard/pages handle API errors cleanly without blocking boot
      }
    })();

    return () => {
      active = false;
    };
    // Intentionally keyed only on user.id so hydration runs once per signed-in session
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);

  const signIn = useCallback(async (email: string, password: string) => {
    setSessionNotice(null);
    if (supabase) {
      const { data, error } = await supabase.auth.signInWithPassword({
        email: email.trim(),
        password,
      });
      if (!error && data.session) {
        wasAuthenticatedRef.current = true;
        manualSignOutRef.current = false;
        setActiveAccessToken(data.session.access_token);
        setUser(extractAuthUser(data.session.user));
      }
      return { error: error?.message ?? null };
    }
    try {
      const res = await localLogin({ email: email.trim(), password });
      localStorage.setItem(LOCAL_TOKEN_STORAGE_KEY, res.access_token);
      setActiveAccessToken(res.access_token);
      wasAuthenticatedRef.current = true;
      manualSignOutRef.current = false;
      setUser({ id: res.user_id, email: res.email, fullName: res.full_name });
      return { error: null };
    } catch (err) {
      return { error: err instanceof Error ? err.message : 'Sign in failed.' };
    }
  }, []);

  const signUp = useCallback(async (params: RegisterParams): Promise<SignUpResult> => {
    setSessionNotice(null);
    const cleanEmail = params.email.trim();
    const cleanName = params.fullName.trim();

    if (supabase) {
      const redirectOrigin =
        typeof window !== 'undefined' ? window.location.origin : 'http://localhost:5173';
      const { data, error } = await supabase.auth.signUp({
        email: cleanEmail,
        password: params.password,
        options: {
          emailRedirectTo: redirectOrigin,
          data: { full_name: cleanName },
        },
      });
      if (error) return { error: error.message };

      if (data.session) {
        wasAuthenticatedRef.current = true;
        manualSignOutRef.current = false;
        setActiveAccessToken(data.session.access_token);
        setUser(extractAuthUser(data.session.user));
        if (params.cycleLength || cleanName) {
          await updateProfile({
            full_name: cleanName,
            default_cycle_length: params.cycleLength ?? 28,
          }).catch(() => undefined);
        }
        if (params.lastPeriodDate) {
          await logPeriod({ start_date: params.lastPeriodDate }).catch(() => undefined);
        }
        window.dispatchEvent(new Event(ONBOARDING_APPLIED_EVENT));
        return { error: null, requiresEmailConfirmation: false };
      }

      // Email confirmation enabled: store onboarding choices locally to apply on first sign-in
      localStorage.setItem(
        PENDING_ONBOARDING_KEY,
        JSON.stringify({
          email: cleanEmail,
          fullName: cleanName,
          cycleLength: params.cycleLength ?? 28,
          lastPeriodDate: params.lastPeriodDate || undefined,
        }),
      );
      return { error: null, requiresEmailConfirmation: true };
    }

    try {
      const res = await localRegister({
        full_name: cleanName,
        email: cleanEmail,
        password: params.password,
        last_period_date: params.lastPeriodDate || null,
        cycle_length: params.cycleLength ?? 28,
      });
      localStorage.setItem(LOCAL_TOKEN_STORAGE_KEY, res.access_token);
      setActiveAccessToken(res.access_token);
      wasAuthenticatedRef.current = true;
      manualSignOutRef.current = false;
      setUser({ id: res.user_id, email: res.email, fullName: res.full_name });
      return { error: null, requiresEmailConfirmation: false };
    } catch (err) {
      return { error: err instanceof Error ? err.message : 'Registration failed.' };
    }
  }, []);

  const signOut = useCallback(async () => {
    manualSignOutRef.current = true;
    wasAuthenticatedRef.current = false;
    setSessionNotice(null);
    setActiveAccessToken(null);
    localStorage.removeItem(LOCAL_TOKEN_STORAGE_KEY);
    setUser(null);
    if (supabase) {
      await supabase.auth.signOut().catch(() => undefined);
    }
  }, []);

  const refreshUserDisplayName = useCallback((fullName: string) => {
    setUser((prev) => (prev ? { ...prev, fullName } : prev));
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        authMode,
        sessionNotice,
        clearSessionNotice,
        signIn,
        signUp,
        signOut,
        refreshUserDisplayName,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
