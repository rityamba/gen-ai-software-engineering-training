import { readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

import { EMPTY } from './ticketForm.js';
import { MAX_FILE_BYTES, MAX_TAGS, fileProblem, parseTags, validateTicket } from './validation.js';

const EMAILS = JSON.parse(readFileSync('../tests/fixtures/email_cases.json', 'utf8'));

const VALID = {
  ...EMPTY,
  customer_id: 'C-1',
  customer_email: 'jo@example.com',
  customer_name: 'Jo',
  subject: 'S',
  description: 'd'.repeat(10),
};

const check = (fields) => Object.keys(validateTicket({ ...VALID, ...fields }));

describe('ticket', () => {
  it('needs the five required fields only', () => {
    expect(check({})).toEqual([]);
    expect(Object.keys(validateTicket(EMPTY)).sort()).toEqual([
      'customer_email',
      'customer_id',
      'customer_name',
      'description',
      'subject',
    ]);
  });

  it.each(['customer_id', 'customer_name', 'customer_email', 'subject', 'description'])(
    '%s must not be blank',
    (field) => {
      expect(check({ [field]: '  \n' })).toEqual([field]);
    },
  );

  it.each([
    ['subject', 1, true],
    ['subject', 200, true],
    ['subject', 201, false],
    ['description', 9, false],
    ['description', 10, true],
    ['description', 2000, true],
    ['description', 2001, false],
  ])('%s of %i characters: valid is %s', (field, count, valid) => {
    expect(check({ [field]: 'x'.repeat(count) })).toEqual(valid ? [] : [field]);
  });

  it('counts characters like the server: after trimming, an emoji once', () => {
    expect(check({ subject: ` ${'s'.repeat(200)}\n` })).toEqual([]);
    expect(check({ description: `   ${'d'.repeat(9)}   ` })).toEqual(['description']);
    expect(check({ subject: '😀'.repeat(200) })).toEqual([]);
    expect(check({ subject: '😀'.repeat(201) })).toEqual(['subject']);
  });

  it('trims the characters the server trims', () => {
    expect(check({ customer_id: '\u0085 ' })).toEqual(['customer_id']);
    // Not white space for the server, unlike for String.trim().
    expect(check({ customer_id: '﻿' })).toEqual([]);
  });

  it.each(EMAILS.valid)('email %j is valid', (email) => {
    expect(check({ customer_email: email })).toEqual([]);
  });

  it.each(EMAILS.invalid)('email %j is invalid', (email) => {
    expect(check({ customer_email: email })).toEqual(['customer_email']);
  });

  it('leaves details of international domains to the server', () => {
    expect(check({ customer_email: 'jo@пошта.укр' })).toEqual([]);
    expect(check({ customer_email: 'jo@пошта.test' })).toEqual(['customer_email']);
    expect(check({ customer_email: 'jo@-bad.укр' })).toEqual(['customer_email']);
  });

  it.each(['customer_id', 'customer_name', 'subject', 'description', 'assigned_to', 'browser'])(
    '%s must be valid Unicode',
    (field) => {
      expect(check({ [field]: 'long enough \ud800' })).toEqual([field]);
    },
  );

  it('optional fields may be empty', () => {
    expect(check({ assigned_to: ' ', browser: '', tags: ' \n ' })).toEqual([]);
  });
});

describe('tags', () => {
  it('one per line; blank lines are skipped and commas kept', () => {
    expect(parseTags(' vip, EU \n\n  \nnew')).toEqual(['vip, EU', 'new']);
  });

  it('at most 50, of valid text', () => {
    const tags = Array(MAX_TAGS).fill('x');
    expect(check({ tags: tags.join('\n') })).toEqual([]);
    expect(check({ tags: [...tags, 'x'].join('\n') })).toEqual(['tags']);
    expect(check({ tags: 'ok\n\ud800' })).toEqual(['tags']);
  });
});

describe('file', () => {
  it.each(['a.csv', 'a.JSON', 'a.b.xml'])('%s is supported', (name) => {
    expect(fileProblem({ name, size: 1 })).toBeNull();
  });

  it.each(['a.txt', 'csv', 'a.csv.zip'])('%s is not supported', (name) => {
    expect(fileProblem({ name, size: 1 })).toMatch(/Unsupported format/);
  });

  it('must be chosen', () => {
    expect(fileProblem(null)).toBe('Choose a file');
  });

  it('may have 5 MB and not one byte more, which is reported before the format', () => {
    expect(fileProblem({ name: 'a.csv', size: MAX_FILE_BYTES })).toBeNull();
    expect(fileProblem({ name: 'a.txt', size: MAX_FILE_BYTES + 1 })).toMatch(/Too large/);
  });
});
