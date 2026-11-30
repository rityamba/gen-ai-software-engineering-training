import { describe, expect, it } from 'vitest';

import { ticket } from './test/api.js';
import { EMPTY, splitDetails, toPayload, toValues } from './ticketForm.js';

const SERVER_OWNED = ['id', 'created_at', 'updated_at', 'resolved_at', 'classification'];

describe('body of a creation', () => {
  it('has category and priority only if chosen, and the source web_form', () => {
    const payload = toPayload(EMPTY);
    expect(payload).not.toHaveProperty('category');
    expect(payload).not.toHaveProperty('priority');
    expect(payload.metadata).toEqual({ source: 'web_form', browser: null, device_type: null });
    const chosen = toPayload({ ...EMPTY, category: 'other', priority: 'low' });
    expect(chosen).toMatchObject({ category: 'other', priority: 'low' });
  });

  it('sends blank optional fields as not supplied', () => {
    const payload = toPayload({ ...EMPTY, assigned_to: ' ', browser: ' ', tags: '\n' });
    expect(payload).toMatchObject({ assigned_to: null, tags: [], metadata: { browser: null } });
  });
});

describe('body of an update', () => {
  const stored = ticket({
    assigned_to: 'al',
    tags: ['two\nlines', 'vip, EU'],
    metadata: { source: 'phone', browser: 'Firefox', device_type: 'tablet' },
  });

  it('of an unchanged form has every editable field as it was, and no other', () => {
    const editable = { ...stored };
    for (const field of SERVER_OWNED) delete editable[field];
    expect(toPayload(toValues(stored), stored)).toEqual(editable);
  });

  it('has the edited tags', () => {
    const values = { ...toValues(stored), tags: 'one\ntwo' };
    expect(toPayload(values, stored).tags).toEqual(['one', 'two']);
  });
});

it('details of the server are shown at their fields', () => {
  expect(
    splitDetails([
      { field: 'subject', message: 'A' },
      { field: 'metadata.browser', message: 'B' },
      { field: 'tags.1', message: 'C' },
      { field: 'tags.2', message: 'D' },
      { field: 'body', message: 'E' },
      { field: 'metadata.source', message: 'F' },
    ]),
  ).toEqual({
    byField: { subject: 'A', browser: 'B', tags: 'C; D' },
    others: ['body: E', 'metadata.source: F'],
  });
});
