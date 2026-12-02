import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { App } from './App.jsx';
import { answer, classification, inTurn, later, stubApi, ticket, unreachable } from './test/api.js';
import { MAX_FILE_BYTES } from './validation.js';

const ONE = 'GET /tickets/id-1';

function start(routes = {}) {
  const api = stubApi({ 'GET /tickets': [ticket()], [ONE]: ticket(), ...routes });
  const user = userEvent.setup({ applyAccept: false });
  render(<App />);
  return { api, user };
}

const button = (name) => screen.getByRole('button', { name });
const field = (name) => screen.getByLabelText(name);
const heading = (name) => screen.findByRole('heading', { level: 1, name });
const nav = (name) => within(screen.getByRole('navigation')).getByRole('button', { name });
const alertText = async (text) =>
  waitFor(() =>
    expect(screen.getAllByRole('alert').map((node) => node.textContent).join()).toMatch(text),
  );
const statusText = async (text) =>
  waitFor(() =>
    expect(screen.getAllByRole('status').map((node) => node.textContent).join()).toMatch(text),
  );

async function openTicket(user) {
  await user.click(await screen.findByRole('button', { name: 'Cannot print' }));
  await heading('Cannot print');
}

async function openForm(user) {
  await user.click(nav('New ticket'));
  await heading('New ticket');
}

async function fill(user) {
  await user.type(field(/^Customer name/), 'Jo Smith');
  await user.type(field(/^Customer id/), 'C-1');
  await user.type(field(/^Customer email/), 'jo@example.com');
  await user.type(field(/^Subject/), 'Cannot print');
  await user.type(field(/^Description/), 'The printer stays silent.');
}

describe('list', () => {
  it('shows that it loads, then the tickets of the API', async () => {
    const wait = later();
    start({ 'GET /tickets': () => wait.promise });
    expect(screen.getByText('Loading tickets…')).toBeInTheDocument();
    wait.resolve([ticket(), ticket({ id: 'id-2', subject: 'Refund', priority: 'urgent' })]);
    expect(await screen.findByText('2 tickets')).toBeInTheDocument();
    const row = screen.getByRole('row', { name: /Refund/ });
    expect(within(row).getByText('Urgent')).toBeInTheDocument();
    expect(screen.queryByText('Loading tickets…')).not.toBeInTheDocument();
  });

  it('offers to create a ticket if there is none', async () => {
    const { user } = start({ 'GET /tickets': [] });
    await screen.findByText('There are no tickets yet.');
    await user.click(button('Create a ticket'));
    await heading('New ticket');
  });

  it('shows a failure and can try again', async () => {
    const { user } = start({ 'GET /tickets': inTurn(unreachable, [ticket()]) });
    await alertText(/Cannot reach the server/);
    await user.click(button('Try again'));
    await screen.findByText('1 ticket');
    expect(screen.queryByText(/Cannot reach/)).not.toBeInTheDocument();
  });

  it('filters by category, priority and status in the API', async () => {
    const all = '/tickets?category=billing_question&priority=urgent&status=in_progress';
    const { api, user } = start({
      'GET /tickets?category=billing_question': [],
      'GET /tickets?category=billing_question&priority=urgent': [],
      [`GET ${all}`]: [],
    });
    await screen.findByText('1 ticket');
    await user.selectOptions(field('Category'), 'Billing question');
    await user.selectOptions(field('Priority'), 'Urgent');
    await user.selectOptions(field('Status'), 'In progress');
    await screen.findByText('No tickets match these filters.');
    expect(api.keys().at(-1)).toBe(`GET ${all}`);
    expect(screen.queryByText('Cannot print')).not.toBeInTheDocument();

    await user.click(button('Clear filters'));
    await screen.findByText('1 ticket');
    expect(field('Category')).toHaveValue('');
  });

  it('ignores the answer to an outdated filter', async () => {
    const slow = later();
    const { user, api } = start({
      'GET /tickets?priority=low': () => slow.promise,
      'GET /tickets?priority=high': [ticket({ subject: 'High one' })],
    });
    await user.selectOptions(field('Priority'), 'Low');
    await user.selectOptions(field('Priority'), 'High');
    await screen.findByText('High one');
    slow.resolve([ticket({ subject: 'Low one' })]);
    await slow.promise;
    expect(api.calls.find(({ key }) => key.endsWith('low')).signal.aborted).toBe(true);
    await waitFor(() => expect(screen.queryByText('Low one')).not.toBeInTheDocument());
    expect(screen.getByText('High one')).toBeInTheDocument();
  });

  it('keeps the filters when coming back from a ticket', async () => {
    const { user } = start({ 'GET /tickets?priority=low': [ticket()] });
    await user.selectOptions(field('Priority'), 'Low');
    await openTicket(user);
    await user.click(button('Back to the list'));
    await heading('Tickets');
    expect(field('Priority')).toHaveValue('low');
  });

  it('can be refreshed', async () => {
    const { user } = start({
      'GET /tickets': inTurn([ticket()], [ticket(), ticket({ id: 'id-2' })]),
    });
    await screen.findByText('1 ticket');
    await user.click(button('Refresh'));
    await screen.findByText('2 tickets');
  });

  it('shows many tickets in steps of 100', async () => {
    const many = Array.from({ length: 101 }, (_, index) => ticket({ id: `id-${index}` }));
    const { user } = start({ 'GET /tickets': many });
    await screen.findByText('Showing 100 of 101');
    expect(screen.getAllByRole('row')).toHaveLength(101);
    await user.click(button('Show more'));
    expect(screen.getAllByRole('row')).toHaveLength(102);
    expect(screen.queryByRole('button', { name: 'Show more' })).not.toBeInTheDocument();
  });

  it('shows ticket text as text, not as HTML', async () => {
    start({ 'GET /tickets': [ticket({ subject: '<img src=x onerror=alert(1)>' })] });
    await screen.findByRole('button', { name: '<img src=x onerror=alert(1)>' });
    expect(document.querySelector('img')).toBeNull();
  });
});

describe('details', () => {
  it('show every field, the metadata and the classification', async () => {
    const full = ticket({
      assigned_to: 'al',
      tags: ['vip'],
      status: 'resolved',
      resolved_at: '2026-01-02T12:00:00Z',
      metadata: { source: 'chat', browser: 'Firefox 130', device_type: 'mobile' },
      classification: classification(),
    });
    const { user } = start({ [ONE]: full });
    await openTicket(user);
    for (const text of ['The printer stays silent.', 'Jo Smith', 'C-1', 'jo@example.com', 'al']) {
      expect(screen.getByText(text)).toBeInTheDocument();
    }
    for (const text of ['vip', 'Chat', 'Firefox 130', 'Mobile', 'Automatic', '65%']) {
      expect(screen.getByText(text)).toBeInTheDocument();
    }
    for (const text of ['Billing question', 'High', 'refund, asap', full.classification.reasoning]) {
      expect(screen.getByText(text)).toBeInTheDocument();
    }
    expect(screen.queryByText('Not yet')).not.toBeInTheDocument();
  });

  it('show an override next to the kept suggestion', async () => {
    const manual = { source: 'manual', overridden_at: '2026-01-03T12:00:00Z' };
    const { user } = start({ [ONE]: ticket({ classification: classification(manual) }) });
    await openTicket(user);
    expect(screen.getByText('Manual')).toBeInTheDocument();
    expect(screen.getByText('Billing question')).toBeInTheDocument();
  });

  it('show values set by hand without a suggestion', async () => {
    const manual = classification({
      category: null,
      priority: null,
      confidence: 0,
      keywords_found: [],
      reasoning: 'Set manually',
      source: 'manual',
      classified_at: null,
      overridden_at: '2026-01-03T12:00:00Z',
    });
    const { user } = start({ [ONE]: ticket({ classification: manual }) });
    await openTicket(user);
    expect(screen.getByText('Set manually')).toBeInTheDocument();
    expect(screen.queryByText('Classified')).not.toBeInTheDocument();
  });

  it('show that they load, a failure, and the way back', async () => {
    const wait = later();
    const { user } = start({ [ONE]: () => wait.promise });
    await user.click(await screen.findByRole('button', { name: 'Cannot print' }));
    expect(screen.getByText('Loading the ticket…')).toBeInTheDocument();
    wait.resolve(answer({ error: 'Ticket not found' }, 404));
    await alertText('Ticket not found');
    await user.click(button('Back to the list'));
    await heading('Tickets');
  });

  it('classify on demand and show the result', async () => {
    const after = ticket({
      category: 'billing_question',
      priority: 'high',
      classification: classification(),
    });
    const { user } = start({
      [ONE]: inTurn(ticket(), after),
      'POST /tickets/id-1/auto-classify': classification(),
    });
    await openTicket(user);
    expect(screen.getByText('This ticket has not been classified.')).toBeInTheDocument();
    await user.click(button('Classify'));
    await statusText('Classified as Billing question, priority High, confidence 65%.');
    expect(await screen.findByText(after.classification.reasoning)).toBeInTheDocument();
    await waitFor(() => expect(screen.getAllByText('Billing question')).toHaveLength(3));
  });

  it('report a failed classification', async () => {
    const { user } = start({ 'POST /tickets/id-1/auto-classify': unreachable });
    await openTicket(user);
    await user.click(button('Classify'));
    await alertText(/Cannot reach the server/);
    expect(button('Classify')).toBeEnabled();
  });

  it('delete only after confirmation', async () => {
    const { api, user } = start({ 'DELETE /tickets/id-1': answer(null, 204) });
    await openTicket(user);
    await user.click(button('Delete'));
    expect(screen.getByRole('dialog', { name: 'Delete this ticket?' })).toBeInTheDocument();
    expect(api.keys()).not.toContain('DELETE /tickets/id-1');
    await user.click(button('Delete ticket'));
    await heading('Tickets');
    await statusText('Ticket deleted.');
    expect(api.keys().filter((key) => key.startsWith('DELETE'))).toHaveLength(1);
  });

  it('do not delete if it is cancelled, also with the Escape key', async () => {
    const { api, user } = start();
    await openTicket(user);
    await user.click(button('Delete'));
    await user.click(button('Cancel'));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    await user.click(button('Delete'));
    // What a browser fires on Escape.
    fireEvent(screen.getByRole('dialog'), new Event('cancel', { cancelable: true }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(api.keys().some((key) => key.startsWith('DELETE'))).toBe(false);
    await heading('Cannot print');
  });

  it('report a failed delete and stay', async () => {
    const { user } = start({
      'DELETE /tickets/id-1': answer({ error: 'Ticket not found' }, 404),
    });
    await openTicket(user);
    await user.click(button('Delete'));
    await user.click(button('Delete ticket'));
    await alertText('Ticket not found');
    await heading('Cannot print');
  });

  it('a finished delete does not take the agent away from another view', async () => {
    const wait = later();
    const { user } = start({ 'DELETE /tickets/id-1': () => wait.promise });
    await openTicket(user);
    await user.click(button('Delete'));
    await user.click(button('Delete ticket'));
    await openForm(user);
    wait.resolve(answer(null, 204));
    await statusText('Ticket deleted.');
    await heading('New ticket');
  });
});

describe('form', () => {
  it('reports every problem before any request, and goes to the first field', async () => {
    const { api, user } = start();
    await openForm(user);
    await user.type(field(/^Customer name/), 'Jo');
    await user.type(field(/^Customer id/), 'C-1');
    await user.type(field(/^Customer email/), 'not-an-email');
    await user.type(field(/^Subject/), 'S');
    await user.type(field(/^Description/), 'short');
    await user.click(button('Create ticket'));

    expect(field(/^Customer email/)).toHaveAccessibleDescription('Must be a valid email address');
    expect(field(/^Description/)).toHaveAccessibleDescription(/at least 10 characters/);
    expect(field(/^Customer email/)).toBeInvalid();
    expect(field(/^Customer email/)).toHaveFocus();
    expect(field(/^Subject/)).not.toBeInvalid();
    await alertText(/not saved/);
    expect(api.keys()).toEqual(['GET /tickets']);

    await user.type(field(/^Description/), ' no more');
    expect(field(/^Description/)).not.toBeInvalid();
  });

  it('leaves category and priority to the classification if nothing is selected', async () => {
    const path = 'POST /tickets?auto_classify=true';
    const { api, user } = start({ [path]: ticket() });
    await openForm(user);
    expect(field('Category')).toHaveDisplayValue('Not specified');
    await fill(user);
    await user.click(field(/^Classify automatically/));
    await user.click(button('Create ticket'));
    await statusText('Ticket created.');
    await heading('Cannot print');
    expect(api.sent(path)).toEqual({
      customer_name: 'Jo Smith',
      customer_id: 'C-1',
      customer_email: 'jo@example.com',
      subject: 'Cannot print',
      description: 'The printer stays silent.',
      status: 'new',
      assigned_to: null,
      tags: [],
      metadata: { source: 'web_form', browser: null, device_type: null },
    });
  });

  it('sends what was chosen, without classification by default', async () => {
    const { api, user } = start({ 'POST /tickets': ticket() });
    await openForm(user);
    await fill(user);
    await user.selectOptions(field('Category'), 'Bug report');
    await user.selectOptions(field('Priority'), 'Low');
    await user.selectOptions(field('Status'), 'In progress');
    await user.selectOptions(field('Device'), 'Tablet');
    await user.type(field('Browser'), 'Firefox');
    await user.type(field('Assigned to'), 'al');
    await user.type(field('Tags'), 'vip, EU{Enter}{Enter}new');
    await user.click(button('Create ticket'));
    await statusText('Ticket created.');
    expect(api.sent('POST /tickets')).toMatchObject({
      category: 'bug_report',
      priority: 'low',
      status: 'in_progress',
      assigned_to: 'al',
      tags: ['vip, EU', 'new'],
      metadata: { source: 'web_form', browser: 'Firefox', device_type: 'tablet' },
    });
  });

  it('edits a ticket and keeps its source; a category is always selected', async () => {
    const { api, user } = start({ 'PUT /tickets/id-1': ticket() });
    await openTicket(user);
    await user.click(button('Edit'));
    await heading('Edit ticket');
    expect(field(/^Subject/)).toHaveValue('Cannot print');
    expect(within(field('Category')).queryByText('Not specified')).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/^Classify automatically/)).not.toBeInTheDocument();
    await user.selectOptions(field('Category'), 'Technical issue');
    await user.click(button('Save changes'));
    await statusText('Ticket saved.');
    await heading('Cannot print');
    const sent = api.sent('PUT /tickets/id-1');
    expect(sent).toMatchObject({ category: 'technical_issue', metadata: { source: 'email' } });
    expect(sent).not.toHaveProperty('id');
  });

  it('shows the problems the server finds at their fields, and keeps what was typed', async () => {
    const details = [
      { field: 'customer_email', message: 'Must be a valid email address' },
      { field: 'body', message: 'Something else' },
    ];
    const { user } = start({
      'POST /tickets': answer({ error: 'Validation failed', details }, 400),
    });
    await openForm(user);
    await fill(user);
    await user.click(button('Create ticket'));
    await alertText('Validation failed — body: Something else');
    expect(field(/^Customer email/)).toBeInvalid();
    expect(field(/^Customer email/)).toHaveFocus();
    expect(field(/^Subject/)).toHaveValue('Cannot print');
  });

  it('keeps what was typed if the server is unreachable', async () => {
    const { user } = start({ 'POST /tickets': unreachable });
    await openForm(user);
    await fill(user);
    await user.click(button('Create ticket'));
    await alertText(/Cannot reach the server. The operation may not have been completed/);
    expect(field(/^Subject/)).toHaveValue('Cannot print');
    expect(button('Create ticket')).toBeEnabled();
    await user.click(button('Dismiss'));
    expect(screen.queryByText(/Cannot reach/)).not.toBeInTheDocument();
  });

  it('cannot be submitted twice', async () => {
    const wait = later();
    const { api, user } = start({ 'POST /tickets': () => wait.promise });
    await openForm(user);
    await fill(user);
    await user.click(button('Create ticket'));
    expect(button('Saving…')).toBeDisabled();
    fireEvent.submit(screen.getByRole('form', { name: 'New ticket' }));
    wait.resolve(ticket());
    await heading('Cannot print');
    expect(api.keys().filter((key) => key.startsWith('POST'))).toHaveLength(1);
  });

  it('asks before unsaved changes are discarded', async () => {
    const { user } = start();
    await openForm(user);
    await user.type(field(/^Subject/), 'Draft');
    await user.click(button('Cancel'));
    const dialog = screen.getByRole('dialog', { name: 'Discard your changes?' });
    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    expect(field(/^Subject/)).toHaveValue('Draft');

    await user.click(nav('Import'));
    await user.click(button('Discard changes'));
    await heading('Import tickets');
  });

  it('a new ticket after discarding another one is empty', async () => {
    const { user } = start();
    await openForm(user);
    await fill(user);
    await user.click(field(/^Classify automatically/));
    await user.click(nav('New ticket'));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Cancel' }));
    expect(field(/^Subject/)).toHaveValue('Cannot print');

    await user.click(nav('New ticket'));
    await user.click(button('Discard changes'));
    for (const name of [/^Customer/, /^Subject/, /^Description/]) {
      for (const control of screen.getAllByLabelText(name)) expect(control).toHaveValue('');
    }
    expect(field(/^Classify automatically/)).not.toBeChecked();
  });

  it('saves a ticket with the most tags and a line break in one of them', async () => {
    const tags = [...Array(49).fill('x'), 'b\nc'];
    const { api, user } = start({ [ONE]: ticket({ tags }), 'PUT /tickets/id-1': ticket() });
    await openTicket(user);
    await user.click(button('Edit'));
    await user.type(field(/^Subject/), '!');
    await user.click(button('Save changes'));
    await statusText('Ticket saved.');
    expect(api.sent('PUT /tickets/id-1')).toMatchObject({ subject: 'Cannot print!', tags });
  });

  it('takes no changes while it is saved, and again after a failure', async () => {
    const wait = later();
    const { user } = start({ 'PUT /tickets/id-1': () => wait.promise });
    await openTicket(user);
    await user.click(button('Edit'));
    await user.click(button('Save changes'));
    await user.type(field(/^Subject/), ' late');
    await user.selectOptions(field('Priority'), 'Low');
    expect(field(/^Subject/)).toHaveValue('Cannot print');
    expect(field('Priority')).toHaveValue('medium');

    const details = [{ field: 'subject', message: 'Rejected' }];
    wait.resolve(answer({ error: 'Validation failed', details }, 400));
    await alertText('Validation failed');
    expect(field(/^Subject/)).toHaveFocus();
    await user.type(field(/^Subject/), '!');
    expect(field(/^Subject/)).toHaveValue('Cannot print!');
  });

  it('does not ask if nothing was changed', async () => {
    const { user } = start();
    await openTicket(user);
    await user.click(button('Edit'));
    await user.type(field(/^Subject/), 'x{Backspace}');
    await user.click(button('Cancel'));
    await heading('Cannot print');
  });

  it('a save that ends after leaving is reported, but does not open the ticket', async () => {
    const wait = later();
    const { user } = start({ 'POST /tickets': () => wait.promise });
    await openForm(user);
    await fill(user);
    await user.click(button('Create ticket'));
    await user.click(nav('Import'));
    await user.click(button('Discard changes'));
    wait.resolve(ticket());
    await statusText('Ticket created.');
    await heading('Import tickets');
  });
});

describe('import', () => {
  const csv = () => new File(['a,b'], 'tickets.csv', { type: 'text/csv' });
  const summary = (failed) => ({
    total: failed + 8,
    successful: 8,
    failed,
    errors: Array.from({ length: failed }, (_, index) => ({
      record: index + 3,
      details: [{ field: 'customer_email', message: `Problem ${index}` }],
    })),
  });

  async function openImport(user) {
    await user.click(nav('Import'));
    await heading('Import tickets');
  }

  // The navigation has a button of the same name.
  function importButton() {
    return within(screen.getByRole('form')).getByRole('button');
  }

  it('shows the summary and every failed record with its problems', async () => {
    const { api, user } = start({ 'POST /tickets/import': summary(2) });
    await openImport(user);
    await user.upload(field(/^File/), csv());
    await user.click(importButton());
    await alertText('Imported 8 of 10 tickets. 2 failed.');
    expect(screen.getByText('Record 3')).toBeInTheDocument();
    expect(screen.getByText('Record 4')).toBeInTheDocument();
    expect(screen.getByText(/Problem 1/)).toBeInTheDocument();
    expect(screen.getAllByText('customer_email')).toHaveLength(2);
    expect(api.calls.at(-1).body.get('file').name).toBe('tickets.csv');
  });

  it('classifies on request, then leads to all tickets', async () => {
    const { user } = start({
      'GET /tickets?priority=low': [],
      'POST /tickets/import?auto_classify=true': summary(0),
    });
    await user.selectOptions(field('Priority'), 'Low');
    await openImport(user);
    await user.upload(field(/^File/), csv());
    await user.click(field(/^Classify automatically/));
    await user.click(importButton());
    await statusText('Imported 8 of 8 tickets.');
    expect(screen.queryByText('Failed records')).not.toBeInTheDocument();
    await user.click(button('Show all tickets'));
    await screen.findByText('1 ticket');
    expect(field('Priority')).toHaveValue('');
  });

  it('shows many failed records in steps of 100', async () => {
    const { user } = start({ 'POST /tickets/import': summary(150) });
    await openImport(user);
    await user.upload(field(/^File/), csv());
    await user.click(importButton());
    await screen.findByText('Showing 100 of 150');
    await user.click(button('Show more'));
    await screen.findByText('Showing 150 of 150');
    expect(screen.getByText('Record 152')).toBeInTheDocument();
  });

  it('explains why a broken file was rejected', async () => {
    const details = [{ field: 'file', message: 'The XML is malformed' }];
    const { user } = start({
      'POST /tickets/import': answer({ error: 'Validation failed', details }, 400),
    });
    await openImport(user);
    await user.upload(field(/^File/), csv());
    await user.click(importButton());
    await alertText('Nothing was imported. Validation failed — The XML is malformed');
    expect(field(/^File/)).toBeInvalid();
  });

  it.each([
    ['is unreachable', unreachable],
    ['sends an unreadable answer', new Response('{"total": 1')],
    ['fails', answer({ error: 'Internal server error' }, 500)],
  ])('does not claim that nothing was imported if the server %s', async (_, response) => {
    const { user } = start({ 'POST /tickets/import': response });
    await openImport(user);
    await user.upload(field(/^File/), csv());
    await user.click(importButton());
    await alertText(/may not have been completed/);
    expect(screen.queryByText(/Nothing was imported/)).not.toBeInTheDocument();
  });

  it.each([
    ['no file', null, 'Choose a file'],
    ['another format', new File(['x'], 'a.txt'), /Unsupported format/],
    ['too large', new File([new Uint8Array(MAX_FILE_BYTES + 1)], 'a.csv'), /Too large/],
  ])('rejects %s before any request', async (_, file, message) => {
    const { api, user } = start();
    await openImport(user);
    if (file) await user.upload(field(/^File/), file);
    await user.click(importButton());
    await alertText(message);
    expect(field(/^File/)).toHaveFocus();
    expect(api.keys().some((key) => key.startsWith('POST'))).toBe(false);
  });

  it('asks to choose a file again if it changed on disk', async () => {
    const { user } = start();
    await openImport(user);
    const file = csv();
    file.arrayBuffer = () => Promise.reject(new Error('changed'));
    await user.upload(field(/^File/), file);
    await user.click(importButton());
    await alertText(/Choose it again/);
  });

  it('shows that it runs and cannot be started twice', async () => {
    const wait = later();
    const { api, user } = start({ 'POST /tickets/import': () => wait.promise });
    await openImport(user);
    await user.upload(field(/^File/), csv());
    await user.click(importButton());
    expect(importButton()).toBeDisabled();
    await statusText('Importing…');
    fireEvent.submit(screen.getByRole('form'));
    wait.resolve(summary(0));
    await statusText('Imported 8 of 8');
    expect(api.keys().filter((key) => key.startsWith('POST'))).toHaveLength(1);
  });
});

describe('keyboard and labels', () => {
  it('a ticket is created with the keyboard only', async () => {
    const { api, user } = start({ 'POST /tickets': ticket() });
    await user.tab();
    await user.tab();
    expect(nav('New ticket')).toHaveFocus();
    await user.keyboard('{Enter}');
    await heading('New ticket');
    expect(screen.getByRole('main')).toHaveFocus();
    for (const text of ['Jo', 'C-1', 'jo@example.com', 'al', 'Subject', 'A long description']) {
      await user.tab();
      await user.keyboard(text);
    }
    await user.keyboard('{Shift>}{Tab}{/Shift}{Enter}');
    await statusText('Ticket created.');
    expect(api.sent('POST /tickets')).toMatchObject({ subject: 'Subject', assigned_to: 'al' });
  });

  it.each(['Tickets', 'New ticket', 'Import'])('every control of %s has a name', async (view) => {
    const { user } = start();
    await user.click(nav(view));
    const controls = document.querySelectorAll('button, input, select, textarea');
    expect(controls.length).toBeGreaterThan(4);
    for (const control of controls) expect(control).toHaveAccessibleName();
    expect(nav(view)).toHaveAttribute('aria-current', 'page');
  });
});
