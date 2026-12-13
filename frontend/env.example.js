// Copy this file to frontend/env.js for static/Vanilla JS hosting without a bundler.
// Only public client values belong here. NEVER put service_role keys or database URLs in frontend files.
window.__PAISAFLOW_ENV__ = {
  API_BASE_URL: 'http://127.0.0.1:8000',
  SUPABASE_URL: 'https://your-project-ref.supabase.co',
  SUPABASE_ANON_KEY: 'your-supabase-anon-publishable-key',
}
