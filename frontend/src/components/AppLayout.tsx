import { useState, type ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import {
  BookOpen,
  CalendarDays,
  ClipboardList,
  Droplets,
  LogOut,
  Menu,
  Moon,
  Salad,
  Sparkles,
  User,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import type { CycleStatus } from '../lib/types';
import { BrandMark } from './BrandMark';

interface AppLayoutProps {
  cycleStatus: CycleStatus | null;
  onOpenLogPeriod: () => void;
  children: ReactNode;
}

const NAV_ITEMS = [
  { to: '/', label: 'Today', icon: Moon },
  { to: '/calendar', label: 'Calendar', icon: CalendarDays },
  { to: '/symptoms', label: 'Symptoms', icon: ClipboardList },
  { to: '/nutrition', label: 'Nutrition', icon: Salad },
  { to: '/biopulse', label: 'BioPulse AI', icon: Sparkles },
  { to: '/learn', label: 'Learn', icon: BookOpen },
  { to: '/profile', label: 'Profile', icon: User },
];

const MOBILE_PRIMARY = NAV_ITEMS.slice(0, 5);

export function AppLayout({ cycleStatus, onOpenLogPeriod, children }: AppLayoutProps) {
  const { user, authMode, signOut } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:flex-col lg:w-64 lg:fixed lg:inset-y-0 border-r border-[var(--pb-border)] bg-[#0c0a1a]/90 backdrop-blur-xl px-5 py-6 z-30">
        <div className="flex items-center gap-3 mb-7">
          <BrandMark size={38} />
          <div>
            <div className="font-editorial text-2xl leading-none tracking-tight">
              Period<span className="text-[var(--pb-rose)]">Bio</span>
            </div>
            <div className="text-[10px] uppercase tracking-[0.16em] text-[var(--pb-text-muted)] mt-1">
              Cycle &amp; Nutrition
            </div>
          </div>
        </div>

        {/* Live Phase Pill */}
        {cycleStatus && (
          <div className="mb-6 rounded-2xl p-3.5 bg-[var(--pb-surface-2)]/75 border border-[var(--pb-border)]">
            <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-[var(--pb-text-muted)]">
              <span>{cycleStatus.has_period_data ? 'Estimated Phase' : 'Get Started'}</span>
              <span
                className="w-2 h-2 rounded-full"
                style={{ backgroundColor: cycleStatus.phase_color }}
              />
            </div>
            <div className="font-editorial text-xl mt-0.5 text-[var(--pb-text)]">
              {cycleStatus.has_period_data ? `${cycleStatus.phase_name} Phase` : 'No Period Logged'}
            </div>
            <div className="text-xs text-[var(--pb-text-secondary)]">
              {cycleStatus.has_period_data
                ? `Day ${cycleStatus.cycle_day} of ~${cycleStatus.effective_cycle_length}`
                : 'Log a period to begin estimates'}
            </div>
          </div>
        )}

        <button
          type="button"
          onClick={onOpenLogPeriod}
          className="pb-btn-primary w-full mb-6 text-xs py-2.5"
        >
          <Droplets size={15} /> Log Period
        </button>

        <nav className="flex-1 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm transition-colors ${
                  isActive
                    ? 'bg-[var(--pb-rose-soft)] text-[var(--pb-text)] border border-[var(--pb-border-hover)] font-medium'
                    : 'text-[var(--pb-text-secondary)] hover:text-[var(--pb-text)] hover:bg-white/[0.04]'
                }`
              }
            >
              <Icon size={17} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="pt-4 mt-4 border-t border-[var(--pb-border)] space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="text-sm font-medium truncate">{user?.fullName}</div>
              <div className="text-[11px] text-[var(--pb-text-muted)] truncate">{user?.email}</div>
            </div>
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-white/[0.05] text-[var(--pb-text-muted)] border border-[var(--pb-border)] shrink-0">
              {authMode === 'supabase' ? 'Cloud' : 'Local'}
            </span>
          </div>
          <button
            type="button"
            onClick={() => void signOut()}
            className="pb-btn-secondary w-full text-xs py-2"
          >
            <LogOut size={14} /> Sign out
          </button>
        </div>
      </aside>

      {/* Mobile Top Bar */}
      <header className="lg:hidden sticky top-0 z-30 flex items-center justify-between px-4 py-3 bg-[#0a0c18]/90 backdrop-blur-xl border-b border-[var(--pb-border)]">
        <div className="flex items-center gap-2.5">
          <BrandMark size={30} />
          <span className="font-editorial text-2xl leading-none">
            Period<span className="text-[var(--pb-rose)]">Bio</span>
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onOpenLogPeriod}
            className="pb-btn-primary text-xs px-3 py-1.5"
          >
            <Droplets size={13} /> Log
          </button>
          <button
            type="button"
            aria-label="Open menu"
            onClick={() => setMobileMenuOpen((v) => !v)}
            className="p-2 rounded-xl border border-[var(--pb-border)] text-[var(--pb-text-secondary)]"
          >
            {mobileMenuOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
        </div>
      </header>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="lg:hidden fixed inset-x-0 top-[57px] z-40 bg-[#120e22]/98 backdrop-blur-xl border-b border-[var(--pb-border)] p-4 space-y-2 pb-animate-in">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setMobileMenuOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm ${
                  isActive
                    ? 'bg-[var(--pb-rose-soft)] text-[var(--pb-text)] font-medium'
                    : 'text-[var(--pb-text-secondary)]'
                }`
              }
            >
              <Icon size={17} />
              <span>{label}</span>
            </NavLink>
          ))}
          <button
            type="button"
            onClick={() => {
              setMobileMenuOpen(false);
              void signOut();
            }}
            className="pb-btn-secondary w-full text-xs mt-2"
          >
            <LogOut size={14} /> Sign out ({user?.fullName})
          </button>
        </div>
      )}

      {/* Main Content Workspace */}
      <div className="flex-1 lg:pl-64 flex flex-col min-h-screen">
        <main className="flex-1 w-full max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6 pb-24 lg:pb-10">
          {children}
        </main>

        <footer className="hidden lg:block max-w-6xl w-full mx-auto px-8 pb-6 pt-3 border-t border-[var(--pb-border)] text-[11px] text-[var(--pb-text-muted)] flex items-center justify-between">
          <span>
            PeriodBio provides cycle-tracking estimates and educational nutrition indicators — not
            medical diagnosis, fertility monitoring, or contraception advice.
          </span>
        </footer>
      </div>

      {/* Mobile Bottom Nav */}
      <nav className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-[#0a0c18]/95 backdrop-blur-xl border-t border-[var(--pb-border)] px-2 py-1.5 flex justify-around">
        {MOBILE_PRIMARY.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 px-2.5 py-1.5 rounded-xl text-[10px] transition-colors ${
                isActive ? 'text-[var(--pb-rose)] font-medium' : 'text-[var(--pb-text-muted)]'
              }`
            }
          >
            <Icon size={18} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
