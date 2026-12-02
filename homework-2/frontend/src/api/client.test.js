import { describe, expect, it } from 'vitest';

import { answer, stubApi, ticket, unreachable } from '../test/api.js';
import {
  MAYBE_DONE,
  UNREACHABLE,
  UNREADABLE,
  classifyTicket,
  createTicket,
  deleteTicket,
  getTicket,
  importTickets,
  listTickets,
  updateTicket,
} from './client.js';

describe('requests', () => {
  it('sends only the chosen filters', async () => {
    const api = stubApi({
      'GET /tickets': [],
      'GET /tickets?category=bug_report&status=new': [ticket()],
    });
    expect(await listTickets({ category: '', priority: '' })).toEqual([]);
    const filters = { category: 'bug_report', priority: '', status: 'new' };
    expect(await listTickets(filters)).toEqual([ticket()]);
    expect(api.calls).toHaveLength(2);
  });

  it('reads, updates, deletes and classifies a ticket by its id', async () => {
    const api = stubApi({
      'GET /tickets/id-1': ticket(),
      'PUT /tickets/id-1': ticket(),
      'DELETE /tickets/id-1': answer(null, 204),
      'POST /tickets/id-1/auto-classify': { category: 'other' },
    });
    expect(await getTicket('id-1')).toEqual(ticket());
    await updateTicket('id-1', { subject: 'x' });
    expect(api.sent('PUT /tickets/id-1')).toEqual({ subject: 'x' });
    expect(await deleteTicket('id-1')).toBeNull();
    expect(await classifyTicket('id-1')).toEqual({ category: 'other' });
  });

  it('asks for classification only when wanted', async () => {
    const api = stubApi({
      'POST /tickets': ticket(),
      'POST /tickets?auto_classify=true': ticket(),
      'POST /tickets/import': {},
      'POST /tickets/import?auto_classify=true': {},
    });
    await createTicket({}, false);
    await createTicket({}, true);
    await importTickets('a.csv', new Blob(['x']), false);
    await importTickets('a.csv', new Blob(['x']), true);
    expect(new Set(api.keys()).size).toBe(4);
  });

  it('sends an import as one named file', async () => {
    const api = stubApi({ 'POST /tickets/import': {} });
    await importTickets('my.csv', new Blob(['x']), false);
    const parts = [...api.calls[0].body.entries()];
    expect(parts).toHaveLength(1);
    expect(parts[0][0]).toBe('file');
    expect(parts[0][1].name).toBe('my.csv');
  });
});

describe('failures have one shape', () => {
  const details = [{ field: 'subject', message: 'Field required' }];

  it.each([
    ['validation', answer({ error: 'Validation failed', details }, 400), 'Validation failed', 400],
    ['not found', answer({ error: 'Ticket not found' }, 404), 'Ticket not found', 404],
    ['no JSON', new Response('<html>', { status: 502 }), /status 502/, 502],
    ['JSON without an error', answer(null, 500), /status 500/, 500],
    ['success that is not JSON', new Response('<html>'), UNREADABLE, 200],
  ])('%s', async (_, response, message, status) => {
    stubApi({ 'GET /tickets/id-1': response });
    await expect(getTicket('id-1')).rejects.toMatchObject({
      name: 'ApiError',
      message: expect.stringMatching(message),
      status,
      details: status === 400 ? details : [],
    });
  });

  it('an unreachable server, with a warning if something may have changed', async () => {
    stubApi({ 'GET /tickets/id-1': unreachable, 'DELETE /tickets/id-1': unreachable });
    await expect(getTicket('id-1')).rejects.toMatchObject({ message: UNREACHABLE, status: 0 });
    await expect(deleteTicket('id-1')).rejects.toMatchObject({
      message: `${UNREACHABLE} ${MAYBE_DONE}`,
      status: 0,
    });
  });

  it.each([
    ['an unreadable success', () => new Response('<html>')],
    ['a failure inside the server', () => answer({ error: 'Internal server error' }, 500)],
  ])('%s of a write may have been completed; of a read it does not matter', async (_, make) => {
    stubApi({
      'GET /tickets/id-1': make(),
      'POST /tickets': make(),
      'PUT /tickets/id-1': make(),
      'DELETE /tickets/id-1': make(),
    });
    for (const write of [
      () => createTicket({}, false),
      () => updateTicket('id-1', {}),
      () => deleteTicket('id-1'),
    ]) {
      await expect(write()).rejects.toThrow(MAYBE_DONE);
    }
    await expect(getTicket('id-1')).rejects.not.toThrow(MAYBE_DONE);
  });

  it('a rejected write has not been completed', async () => {
    stubApi({ 'DELETE /tickets/id-1': answer({ error: 'Ticket not found' }, 404) });
    await expect(deleteTicket('id-1')).rejects.toThrow(/^Ticket not found$/);
  });

  it('a cancelled request is not reported as an unreachable server', async () => {
    const controller = new AbortController();
    stubApi({
      'GET /tickets/id-1': () => {
        controller.abort();
        throw controller.signal.reason;
      },
    });
    await expect(getTicket('id-1', controller.signal)).rejects.toMatchObject({
      name: 'AbortError',
    });
  });
});
