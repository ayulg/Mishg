// No endpoint names or authentication contracts are assumed.
export async function apiRequest(path, { method = 'GET', body, signal, token, backend = 'case' } = {}) {
  const base = (backend === 'ai' ? import.meta.env.VITE_AI_BASE_URL : import.meta.env.VITE_API_BASE_URL)?.trim() || (backend === 'ai' ? '/ai-api/' : '/case-api/');
  if (!path.startsWith('/') || path.startsWith('//')) throw new Error('Use a backend-relative endpoint path.');
  const root = new URL(base.endsWith('/') ? base : `${base}/`, window.location.origin);
  const url = new URL(path.slice(1), root);
  if (url.origin !== root.origin || !url.pathname.startsWith(root.pathname)) throw new Error('Endpoint is outside the API base.');
  if (url.protocol !== 'https:' && !(['localhost', '127.0.0.1', '[::1]'].includes(url.hostname) && url.protocol === 'http:')) throw new Error('Use HTTPS for the backend.');
  const headers = { Accept: 'application/json' };
  const multipart = body instanceof FormData;
  if (body !== undefined && !multipart) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(url, {
    method, headers, signal, cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer', redirect: 'error',
    body: body === undefined ? undefined : multipart ? body : JSON.stringify(body),
  });
  if (!response.ok) { const error = new Error(`Request failed (${response.status}).`); error.status = response.status; throw error; }
  if (response.status === 204) return null;
  return response.json();
}
