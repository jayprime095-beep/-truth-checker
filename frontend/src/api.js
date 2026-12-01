
import { API_BASE_URL } from './config.js';

export { API_BASE_URL };

/** Shared HTTP helper for the FastAPI backend.
 * Supports JSON requests and secure login cookies.
 */
export async function apiRequest(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const hasBody = options.body !== undefined && options.body !== null;
  let body = options.body;

  if (hasBody && !(body instanceof FormData) && typeof body !== 'string') {
    headers.set('Content-Type', 'application/json');
    body = JSON.stringify(body);
  }

  const response = await fetch(
    `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`,
    {
      ...options,
      headers,
      body,
      credentials: 'include',
    }
  );

  const contentType = response.headers.get('content-type') || '';

  const payload = contentType.includes('application/json')
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const message = typeof payload === 'object' && payload !== null
      ? (payload.detail || payload.message || `Request failed (${response.status})`)
      : (payload || `Request failed (${response.status})`);

    throw new Error(message);
  }

  return payload;
}
