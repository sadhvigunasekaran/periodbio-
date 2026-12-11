-- ============================================================================
-- PeriodBio — Migration 001: Initial Relational Schema, Indexes & RLS Policies
-- Target: Supabase PostgreSQL 15+ (purely additive — zero DROP/TRUNCATE)
--
-- Security & Postgres best practices applied:
-- 1. Row Level Security enabled on every public table.
-- 2. All policies scoped explicitly to `TO authenticated` (no `auth.role()`).
-- 3. `auth.uid()` wrapped in `(select auth.uid())` for single-eval query plans.
-- 4. UPDATE policies enforce both USING and WITH CHECK (prevents ownership swap).
-- 5. `ai_messages` INSERT and UPDATE policies validate both `user_id` AND
--    parent conversation ownership via `public.ai_conversations`.
-- 6. Direct client DELETE is disabled on `profiles` and `user_preferences` so
--    account deletion is handled securely via Supabase Auth (`on delete cascade`).
-- 7. `anon` role has zero table privileges on personal health data.
-- 8. Auto-provisioning trigger lives in non-exposed `private` schema with
--    `set search_path = ''` and EXECUTE revoked from PUBLIC/anon/authenticated.
-- 9. Explicit indexes on all foreign key and RLS predicate columns.
-- ============================================================================

create extension if not exists pgcrypto;

-- Non-exposed schema for privileged trigger helpers
create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

-- ── 1. PROFILES ──────────────────────────────────────────────────────────────

create table if not exists public.profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    full_name text not null default '',
    default_cycle_length smallint not null default 28
        constraint profiles_cycle_length_check check (default_cycle_length between 21 and 45),
    default_period_length smallint not null default 5
        constraint profiles_period_length_check check (default_period_length between 2 and 10),
    age_years smallint
        constraint profiles_age_years_check check (age_years is null or age_years between 13 and 100),
    height_cm numeric(5, 1)
        constraint profiles_height_cm_check check (height_cm is null or height_cm between 100 and 230),
    weight_kg numeric(5, 1)
        constraint profiles_weight_kg_check check (weight_kg is null or weight_kg between 30 and 250),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- ── 2. USER PREFERENCES ──────────────────────────────────────────────────────

create table if not exists public.user_preferences (
    user_id uuid primary key references auth.users(id) on delete cascade,
    dietary_preference text not null default 'indian_balanced'
        constraint user_preferences_diet_check check (
            dietary_preference in ('indian_balanced', 'vegetarian', 'vegan', 'eggetarian', 'pescatarian', 'general')
        ),
    unit_system text not null default 'metric'
        constraint user_preferences_unit_check check (unit_system in ('metric', 'imperial')),
    show_scientific_disclaimers boolean not null default true,
    cycle_reminders_enabled boolean not null default false,
    updated_at timestamptz not null default now()
);

-- ── 3. PERIOD LOGS ───────────────────────────────────────────────────────────

create table if not exists public.period_logs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    start_date date not null,
    end_date date,
    flow_intensity text not null default 'moderate'
        constraint period_logs_flow_check check (flow_intensity in ('spotting', 'light', 'moderate', 'heavy')),
    notes text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint period_logs_date_order_check check (end_date is null or end_date >= start_date),
    constraint period_logs_user_start_unique unique (user_id, start_date)
);

create index if not exists period_logs_user_start_idx
    on public.period_logs (user_id, start_date desc);

-- ── 4. SYMPTOM LOGS ──────────────────────────────────────────────────────────

create table if not exists public.symptom_logs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    log_date date not null,
    symptoms text[] not null default '{}',
    mood smallint not null default 5
        constraint symptom_logs_mood_check check (mood between 1 and 10),
    energy smallint not null default 5
        constraint symptom_logs_energy_check check (energy between 1 and 10),
    notes text,
    cycle_day_snapshot smallint
        constraint symptom_logs_cycle_day_check check (cycle_day_snapshot is null or cycle_day_snapshot between 1 and 45),
    phase_snapshot text
        constraint symptom_logs_phase_check check (
            phase_snapshot is null or phase_snapshot in ('menstrual', 'follicular', 'ovulation', 'luteal')
        ),
    logged_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint symptom_logs_user_date_unique unique (user_id, log_date)
);

create index if not exists symptom_logs_user_date_idx
    on public.symptom_logs (user_id, log_date desc);

-- ── 5. AI CONVERSATIONS & MESSAGES (BIOPULSE) ────────────────────────────────

create table if not exists public.ai_conversations (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    title text not null default 'BioPulse Chat',
    context_type text not null default 'chat'
        constraint ai_conversations_type_check check (context_type in ('chat', 'daily_insight', 'symptom_advice')),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists ai_conversations_user_updated_idx
    on public.ai_conversations (user_id, updated_at desc);

create table if not exists public.ai_messages (
    id uuid primary key default gen_random_uuid(),
    conversation_id uuid not null references public.ai_conversations(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    role text not null
        constraint ai_messages_role_check check (role in ('user', 'assistant')),
    content text not null,
    model_used text,
    cycle_context jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

create index if not exists ai_messages_conversation_created_idx
    on public.ai_messages (conversation_id, created_at asc);

create index if not exists ai_messages_user_id_idx
    on public.ai_messages (user_id);

-- ── 6. UPDATED_AT TRIGGER (SECURITY INVOKER) ─────────────────────────────────

create or replace function public.set_updated_at()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

create trigger trg_profiles_updated_at
    before update on public.profiles
    for each row execute function public.set_updated_at();

create trigger trg_user_preferences_updated_at
    before update on public.user_preferences
    for each row execute function public.set_updated_at();

create trigger trg_period_logs_updated_at
    before update on public.period_logs
    for each row execute function public.set_updated_at();

create trigger trg_symptom_logs_updated_at
    before update on public.symptom_logs
    for each row execute function public.set_updated_at();

create trigger trg_ai_conversations_updated_at
    before update on public.ai_conversations
    for each row execute function public.set_updated_at();

-- ── 7. AUTH USER AUTO-PROVISIONING TRIGGER (PRIVATE SCHEMA) ──────────────────

create or replace function private.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
    display_name text;
begin
    display_name := coalesce(nullif(trim(new.raw_user_meta_data->>'full_name'), ''), 'Member');
    insert into public.profiles (id, full_name)
    values (new.id, display_name)
    on conflict (id) do nothing;

    insert into public.user_preferences (user_id)
    values (new.id)
    on conflict (user_id) do nothing;

    return new;
end;
$$;

revoke execute on function private.handle_new_user() from public, anon, authenticated;

create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function private.handle_new_user();

-- ── 8. EXPLICIT ROLE GRANTS & ROW LEVEL SECURITY ─────────────────────────────

revoke all on public.profiles from anon;
revoke all on public.user_preferences from anon;
revoke all on public.period_logs from anon;
revoke all on public.symptom_logs from anon;
revoke all on public.ai_conversations from anon;
revoke all on public.ai_messages from anon;

-- Profiles & preferences: NO direct client DELETE (account deletion cascades via auth.users)
grant select, insert, update on public.profiles to authenticated;
grant select, insert, update on public.user_preferences to authenticated;
grant select, insert, update, delete on public.period_logs to authenticated;
grant select, insert, update, delete on public.symptom_logs to authenticated;
grant select, insert, update, delete on public.ai_conversations to authenticated;
grant select, insert, update, delete on public.ai_messages to authenticated;

alter table public.profiles enable row level security;
alter table public.user_preferences enable row level security;
alter table public.period_logs enable row level security;
alter table public.symptom_logs enable row level security;
alter table public.ai_conversations enable row level security;
alter table public.ai_messages enable row level security;

-- profiles policies (SELECT, INSERT, UPDATE only)
create policy "profiles_select_own"
    on public.profiles for select
    to authenticated
    using ((select auth.uid()) = id);

create policy "profiles_insert_own"
    on public.profiles for insert
    to authenticated
    with check ((select auth.uid()) = id);

create policy "profiles_update_own"
    on public.profiles for update
    to authenticated
    using ((select auth.uid()) = id)
    with check ((select auth.uid()) = id);

-- user_preferences policies (SELECT, INSERT, UPDATE only)
create policy "user_preferences_select_own"
    on public.user_preferences for select
    to authenticated
    using ((select auth.uid()) = user_id);

create policy "user_preferences_insert_own"
    on public.user_preferences for insert
    to authenticated
    with check ((select auth.uid()) = user_id);

create policy "user_preferences_update_own"
    on public.user_preferences for update
    to authenticated
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);

-- period_logs policies
create policy "period_logs_select_own"
    on public.period_logs for select
    to authenticated
    using ((select auth.uid()) = user_id);

create policy "period_logs_insert_own"
    on public.period_logs for insert
    to authenticated
    with check ((select auth.uid()) = user_id);

create policy "period_logs_update_own"
    on public.period_logs for update
    to authenticated
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);

create policy "period_logs_delete_own"
    on public.period_logs for delete
    to authenticated
    using ((select auth.uid()) = user_id);

-- symptom_logs policies
create policy "symptom_logs_select_own"
    on public.symptom_logs for select
    to authenticated
    using ((select auth.uid()) = user_id);

create policy "symptom_logs_insert_own"
    on public.symptom_logs for insert
    to authenticated
    with check ((select auth.uid()) = user_id);

create policy "symptom_logs_update_own"
    on public.symptom_logs for update
    to authenticated
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);

create policy "symptom_logs_delete_own"
    on public.symptom_logs for delete
    to authenticated
    using ((select auth.uid()) = user_id);

-- ai_conversations policies
create policy "ai_conversations_select_own"
    on public.ai_conversations for select
    to authenticated
    using ((select auth.uid()) = user_id);

create policy "ai_conversations_insert_own"
    on public.ai_conversations for insert
    to authenticated
    with check ((select auth.uid()) = user_id);

create policy "ai_conversations_update_own"
    on public.ai_conversations for update
    to authenticated
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);

create policy "ai_conversations_delete_own"
    on public.ai_conversations for delete
    to authenticated
    using ((select auth.uid()) = user_id);

-- ai_messages policies (INSERT & UPDATE validate both user_id AND parent conversation ownership)
create policy "ai_messages_select_own"
    on public.ai_messages for select
    to authenticated
    using ((select auth.uid()) = user_id);

create policy "ai_messages_insert_own"
    on public.ai_messages for insert
    to authenticated
    with check (
        (select auth.uid()) = user_id
        and exists (
            select 1 from public.ai_conversations c
            where c.id = conversation_id
              and c.user_id = (select auth.uid())
        )
    );

create policy "ai_messages_update_own"
    on public.ai_messages for update
    to authenticated
    using (
        (select auth.uid()) = user_id
        and exists (
            select 1 from public.ai_conversations c
            where c.id = conversation_id
              and c.user_id = (select auth.uid())
        )
    )
    with check (
        (select auth.uid()) = user_id
        and exists (
            select 1 from public.ai_conversations c
            where c.id = conversation_id
              and c.user_id = (select auth.uid())
        )
    );

create policy "ai_messages_delete_own"
    on public.ai_messages for delete
    to authenticated
    using ((select auth.uid()) = user_id);
