# ================================================================
# config.py — Supabase connection setup
# This file is imported by every route file
# ================================================================

import os
from supabase import create_client, Client
from dotenv import load_dotenv

# Load .env file variables into environment
load_dotenv()

# Read Supabase project URL and anon key from .env
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Stop the app if credentials are missing
if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("SUPABASE_URL and SUPABASE_KEY are missing from .env")

# Create and export the Supabase client used in all routes
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)