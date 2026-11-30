import { vi } from 'vitest';

export function ticket(fields = {}) {
  return {
    id: 'id-1',
    customer_id: 'C-1',
    customer_email: 'jo@example.com',
    customer_name: 'Jo Smith',
    subject: 'Cannot print',
    description: 'The printer stays silent.',
    category: 'other',
    priority: 'medium',
    status: 'new',
    assigned_to: null,
    tags: [],
    metadata: { source: 'email', browser: null, device_type: null },
    created_at: '2026-01-01T12:00:00Z',
    updated_at: '2026-01-01T12:00:00Z',
    resolved_at: null,
    classification: null,
    ...fields,
  };
}

export const classification = (fields = {}) => ({
  category: 'billing_question',
  priority: 'high',
  confidence: 0.65,
  reasoning: 'Category billing_question: matched "refund".',
  keywords_found: ['refund', 'asap'],
  source: 'auto',
  classified_at: '2026-01-01T12:00:00Z',
  overridden_at: null,
  ...fields,
});

export function answer(body, status = 200) {
  return new Response(status === 204 ? null : JSON.stringify(body), { status });
}

export const unreachable = () => {
  throw new TypeError('Failed to fetch');
};

class InTurn {
  constructor(routes) {
    this.routes = routes;
  }

  next() {
    return this.routes.length > 1 ? this.routes.shift() : this.routes[0];
  }
}

export const inTurn = (...routes) => new InTurn(routes);

/**
 * Replace fetch. Routes map "METHOD path" to a body, a Response, a function (called with the
 * request) or inTurn(...) of these, used one per call; the last one is kept.
 */
export function stubApi(routes) {
  const calls = [];
  const stub = vi.fn(async (path, options = {}) => {
    const key = `${options.method ?? 'GET'} ${path}`;
    if (!(key in routes)) throw new Error(`Unexpected request: ${key}`);
    const call = { key, body: options.body, signal: options.signal };
    calls.push(call);
    let route = routes[key];
    if (route instanceof InTurn) route = route.next();
    const result = typeof route === 'function' ? await route(call) : route;
    return result instanceof Response ? result.clone() : answer(result);
  });
  vi.stubGlobal('fetch', stub);
  return {
    calls,
    keys: () => calls.map(({ key }) => key),
    sent: (key) => JSON.parse(calls.findLast((call) => call.key === key).body),
  };
}

/** A promise that the test settles. */
export function later() {
  let resolve;
  const promise = new Promise((settle) => {
    resolve = settle;
  });
  return { promise, resolve };
}
