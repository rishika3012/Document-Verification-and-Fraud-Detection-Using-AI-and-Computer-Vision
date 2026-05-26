const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export async function analyzeAadhaar(file) {
  const form = new FormData();
  form.append('file', file);

  const res = await fetch(`${API_URL}/analyze`, {
    method: 'POST',
    body: form,
  });

  if (!res.ok) {
    let detail = 'Unknown error';
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch (_) {}
    throw new Error(detail);
  }

  return res.json();
}

export async function checkHealth() {
  const res = await fetch(`${API_URL}/health`);
  return res.json();
}
