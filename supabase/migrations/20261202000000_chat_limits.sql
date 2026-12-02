-- Shared request counters survive restarts and apply across application instances.
create table if not exists public.chat_usage (
  bucket text primary key,
  requests integer not null check (requests >= 0),
  expires_at timestamptz not null
);
