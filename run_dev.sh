#!/usr/bin/env bash
# Local run with the in-memory test backend and sample data (no Supabase needed). Data vanishes on restart.
export MAGICBOOK_BACKEND=memory MAGICBOOK_SEED=${MAGICBOOK_SEED-1} SUPABASE_URL=http://memory SUPABASE_ANON_KEY=memory
exec streamlit run app.py --server.port "${PORT:-8599}" --server.headless true "$@"
