-- SWAAMI TECH WhatsApp bot: run this once in Supabase > SQL Editor.

create extension if not exists vector;

-- Website / document knowledge base (RAG)
create table if not exists documents (
    id bigserial primary key,
    url text not null,
    chunk text not null,
    embedding vector(768),
    created_at timestamptz default now()
);
create index if not exists documents_embedding_idx
    on documents using ivfflat (embedding vector_cosine_ops) with (lists = 100);

-- Per-user chat history
create table if not exists sessions (
    wa_id text primary key,
    history jsonb not null default '[]'::jsonb,
    updated_at timestamptz default now()
);

-- Quote requests captured by the bot
create table if not exists leads (
    id bigserial primary key,
    wa_id text not null,
    name text,
    requirements text,
    language text,
    status text default 'new',        -- new | quoted | closed
    created_at timestamptz default now()
);

-- Booked appointments (mirror of Google Calendar events)
create table if not exists appointments (
    id bigserial primary key,
    wa_id text not null,
    name text,
    topic text,
    start_ts timestamptz,
    end_ts timestamptz,
    event_id text,
    created_at timestamptz default now()
);

-- Webhook dedupe (Meta retries deliveries)
create table if not exists processed_messages (
    message_id text primary key,
    created_at timestamptz default now()
);

-- Vector similarity search used by the bot
create or replace function match_documents(
    query_embedding vector(768),
    match_count int default 5
)
returns table (id bigint, url text, chunk text, similarity float)
language sql stable
as $$
    select d.id, d.url, d.chunk,
           1 - (d.embedding <=> query_embedding) as similarity
    from documents d
    order by d.embedding <=> query_embedding
    limit match_count;
$$;
