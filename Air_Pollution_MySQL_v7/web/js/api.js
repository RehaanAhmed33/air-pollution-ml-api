export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}

// The forecast model may sit on a free host that needs about a minute to wake,
// so the timeout is generous. The caller shows a loading state meanwhile.
export async function api(path, params = {}, headers = {}) {
  const url = new URL(path, window.location.origin);
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, v);
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 75000);
  try {
    const response = await fetch(url, { headers, signal: controller.signal });
    let data = null;
    try { data = await response.json(); } catch { /* non-JSON body */ }
    if (!response.ok) {
      throw new ApiError((data && data.error) || `The server answered with status ${response.status}.`, response.status);
    }
    return data;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err.name === 'AbortError') throw new ApiError('The request took too long. Try again in a moment.', 0);
    throw new ApiError('Cannot reach the Hawa server. Check that it is running.', 0);
  } finally {
    clearTimeout(timer);
  }
}
