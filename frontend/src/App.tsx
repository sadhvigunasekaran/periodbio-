import { useCallback, useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppLayout } from './components/AppLayout';
import { BrandMark } from './components/BrandMark';
import { LogPeriodModal } from './components/LogPeriodModal';
import { AuthProvider, ONBOARDING_APPLIED_EVENT, useAuth } from './context/AuthContext';
import { fetchProfile, fetchTodayInsights } from './lib/api';
import type { DailyInsights } from './lib/types';
import { AuthPage } from './pages/AuthPage';
import { BioPulsePage } from './pages/BioPulsePage';
import { CalendarPage } from './pages/CalendarPage';
import { DashboardPage } from './pages/DashboardPage';
import { LearnPage } from './pages/LearnPage';
import { NutritionPage } from './pages/NutritionPage';
import { ProfilePage } from './pages/ProfilePage';
import { SymptomsPage } from './pages/SymptomsPage';

function AuthenticatedWorkspace() {
  const { user, loading } = useAuth();
  const [insights, setInsights] = useState<DailyInsights | null>(null);
  const [insightsLoading, setInsightsLoading] = useState(false);
  const [insightsError, setInsightsError] = useState<string | null>(null);
  const [showDetailedDisclaimers, setShowDetailedDisclaimers] = useState(true);
  const [logModalOpen, setLogModalOpen] = useState(false);

  const loadInsights = useCallback(async () => {
    if (!user) return;
    setInsightsLoading(true);
    setInsightsError(null);
    try {
      const [data, profile] = await Promise.all([
        fetchTodayInsights(),
        fetchProfile().catch(() => null),
      ]);
      setInsights(data);
      if (profile) {
        setShowDetailedDisclaimers(profile.preferences.show_scientific_disclaimers);
      }
    } catch (err) {
      setInsightsError(err instanceof Error ? err.message : 'Unable to load cycle insights.');
    } finally {
      setInsightsLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (user) {
      void loadInsights();
    } else {
      setInsights(null);
      setShowDetailedDisclaimers(true);
    }
  }, [user, loadInsights]);

  useEffect(() => {
    const handleOnboardingApplied = () => {
      void loadInsights();
    };
    window.addEventListener(ONBOARDING_APPLIED_EVENT, handleOnboardingApplied);
    return () => window.removeEventListener(ONBOARDING_APPLIED_EVENT, handleOnboardingApplied);
  }, [loadInsights]);

  if (loading) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-4">
        <BrandMark size={56} />
        <div className="flex items-center gap-2">
          <div className="pb-dot" />
          <div className="pb-dot" />
          <div className="pb-dot" />
        </div>
      </div>
    );
  }

  if (!user) {
    return <AuthPage />;
  }

  return (
    <>
      <AppLayout
        cycleStatus={insights?.cycle ?? null}
        onOpenLogPeriod={() => setLogModalOpen(true)}
      >
        <Routes>
          <Route
            path="/"
            element={
              <DashboardPage
                insights={insights}
                loading={insightsLoading}
                error={insightsError}
                showDetailedDisclaimers={showDetailedDisclaimers}
                onRefresh={() => void loadInsights()}
                onOpenLogPeriod={() => setLogModalOpen(true)}
              />
            }
          />
          <Route
            path="/calendar"
            element={
              <CalendarPage
                cycleStatus={insights?.cycle ?? null}
                onDataChanged={() => void loadInsights()}
              />
            }
          />
          <Route path="/symptoms" element={<SymptomsPage />} />
            <Route
              path="/nutrition"
              element={
                <NutritionPage
                  cycleStatus={insights?.cycle ?? null}
                  showDetailedDisclaimers={showDetailedDisclaimers}
                />
              }
            />
          <Route
            path="/biopulse"
            element={<BioPulsePage cycleStatus={insights?.cycle ?? null} />}
          />
          <Route path="/learn" element={<LearnPage />} />
          <Route
            path="/profile"
            element={<ProfilePage onProfileUpdated={() => void loadInsights()} />}
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppLayout>

      <LogPeriodModal
        open={logModalOpen}
        onClose={() => setLogModalOpen(false)}
        onSaved={() => void loadInsights()}
        defaultCycleLength={insights?.cycle.effective_cycle_length ?? 28}
      />
    </>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AuthenticatedWorkspace />
      </AuthProvider>
    </BrowserRouter>
  );
}
