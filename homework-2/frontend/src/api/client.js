// The only module that calls fetch. Every failure becomes an ApiError.

export const UNREACHABLE = 'Cannot reach the server.';
export const MAYBE_DONE = 'The operation may not have been completed.';
export const UNREADABLE = 'The server sent an answer that could not be read.';

export class ApiError extends Error {
  constructor(message, { status = 0, details = [] } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

async function request(path, options = {}) {
  // After a failed write it is not known whether the server has done it.
  const uncertain = (message) =>
    (options.method ?? 'GET') === 'GET' ? message : `${message} ${MAYBE_DONE}`;

  let response;
  try {
    response = await fetch(path, options);
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new ApiError(uncertain(UNREACHABLE));
  }
  if (response.status === 204) return null;

  const { status } = response;
  let body;
  try {
    body = await response.json();
  } catch (error) {
    if (options.signal?.aborted) throw error;
    if (response.ok) throw new ApiError(uncertain(UNREADABLE), { status });
  }
  if (!response.ok) {
    const message = body?.error ?? `The server failed to answer (status ${status}).`;
    // "Internal server error" has no full stop.
    throw new ApiError(status < 500 ? message : uncertain(message.replace(/\.?$/, '.')), {
      status,
      details: body?.details ?? [],
    });
  }
  return body;
}

function send(method, path, data) {
  return request(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
}

const ticketPath = (id) => `/tickets/${encodeURIComponent(id)}`;
const withFlag = (path, autoClassify) => (autoClassify ? `${path}?auto_classify=true` : path);

export function listTickets(filters, signal) {
  const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value));
  return request(query.size ? `/tickets?${query}` : '/tickets', { signal });
}

export const getTicket = (id, signal) => request(ticketPath(id), { signal });

export const createTicket = (data, autoClassify) =>
  send('POST', withFlag('/tickets', autoClassify), data);

export const updateTicket = (id, data) => send('PUT', ticketPath(id), data);

export const deleteTicket = (id) => request(ticketPath(id), { method: 'DELETE' });

export const classifyTicket = (id) => request(`${ticketPath(id)}/auto-classify`, { method: 'POST' });

export function importTickets(name, content, autoClassify) {
  const body = new FormData();
  body.append('file', content, name);
  return request(withFlag('/tickets/import', autoClassify), { method: 'POST', body });
}
