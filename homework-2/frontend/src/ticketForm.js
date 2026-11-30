// Conversion between a ticket and the values of the form.

import { parseTags, trim } from './validation.js';

export const EMPTY = {
  customer_id: '',
  customer_name: '',
  customer_email: '',
  subject: '',
  description: '',
  category: '',
  priority: '',
  status: 'new',
  assigned_to: '',
  tags: '',
  browser: '',
  device_type: '',
};

const tagsText = (tags) => tags.join('\n');

export function toValues(ticket) {
  const { metadata, ...fields } = ticket;
  const all = {
    ...fields,
    tags: tagsText(ticket.tags),
    browser: metadata.browser,
    device_type: metadata.device_type,
  };
  return Object.fromEntries(Object.keys(EMPTY).map((field) => [field, all[field] ?? '']));
}

/** The body of a creation, or of an update of `ticket`. Server-owned fields are never sent. */
export function toPayload(values, ticket = null) {
  const { category, priority, assigned_to, tags, browser, device_type, ...required } = values;
  // A tag that came from the API can contain a line break; untouched tags are sent as they were.
  const untouched = ticket && tags === tagsText(ticket.tags);
  return {
    ...required,
    // Only what was chosen, so that classification can fill the rest (D26).
    ...(category && { category }),
    ...(priority && { priority }),
    assigned_to: trim(assigned_to) || null,
    tags: untouched ? ticket.tags : parseTags(tags),
    metadata: {
      source: ticket ? ticket.metadata.source : 'web_form',
      browser: trim(browser) || null,
      device_type: device_type || null,
    },
  };
}

/** Split the server's details into messages by form field and those with no field to show at. */
export function splitDetails(details) {
  const byField = {};
  const others = [];
  for (const { field, message } of details) {
    const name = field.replace(/^metadata\./, '').replace(/^tags\..*/, 'tags');
    if (name in EMPTY) byField[name] = byField[name] ? `${byField[name]}; ${message}` : message;
    else others.push(`${field}: ${message}`);
  }
  return { byField, others };
}
