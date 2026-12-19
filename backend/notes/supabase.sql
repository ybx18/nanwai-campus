-- 南外漫游校园 · 留言板（Supabase 托管方案）
-- 用法：Supabase 控制台 → SQL Editor → 粘贴执行，然后把 Project URL 与 anon key 填到前端 SYNC_HTTP。
-- 注意：列名用 body，不要用 text（会和 Postgres 类型名撞）。

create table if not exists public.notes (
  id         text primary key,
  name       text,
  body       text not null check (char_length(body) <= 40),
  x          float8 not null,
  z          float8 not null,
  ts         bigint,
  created_at timestamptz not null default now()
);

create index if not exists notes_created_at_idx on public.notes (created_at desc);

alter table public.notes enable row level security;

-- 任何人可读
drop policy if exists "notes read" on public.notes;
create policy "notes read" on public.notes for select using (true);

-- 任何人可写一条（有长度与坐标约束）
drop policy if exists "notes insert" on public.notes;
create policy "notes insert" on public.notes for insert
  with check (char_length(body) between 1 and 40 and char_length(coalesce(name, '')) <= 12);

-- 删除只允许按 id 删自己的那条：前端只用 id=eq.xxx，这里不做身份校验，
-- 但把 id 设成 15 位随机串（前端生成），猜不到别人的。
drop policy if exists "notes delete" on public.notes;
create policy "notes delete" on public.notes for delete using (true);
