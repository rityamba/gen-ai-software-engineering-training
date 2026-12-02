import { useEffect, useRef, useState } from 'react';

import { createTicket, updateTicket } from '../api/client.js';
import { useAlive } from '../hooks.js';
import { CATEGORIES, DEVICE_TYPES, PRIORITIES, STATUSES } from '../options.js';
import { EMPTY, splitDetails, toPayload, toValues } from '../ticketForm.js';
import { validateTicket } from '../validation.js';
import { Field, Select } from './Field.jsx';

// Order of the form. Not type="email": browsers rewrite what is typed into it.
const FIELDS = [
  { name: 'customer_name', label: 'Customer name', required: true },
  { name: 'customer_id', label: 'Customer id', required: true },
  { name: 'customer_email', label: 'Customer email', required: true, inputMode: 'email' },
  { name: 'assigned_to', label: 'Assigned to' },
  { name: 'subject', label: 'Subject', required: true, wide: true, hint: 'Up to 200 characters' },
  {
    name: 'description',
    label: 'Description',
    required: true,
    wide: true,
    rows: 6,
    hint: 'From 10 to 2000 characters',
  },
  { name: 'category', label: 'Category', values: CATEGORIES, unspecified: true },
  { name: 'priority', label: 'Priority', values: PRIORITIES, unspecified: true },
  { name: 'status', label: 'Status', values: STATUSES },
  { name: 'device_type', label: 'Device', values: DEVICE_TYPES, empty: 'Unknown' },
  { name: 'browser', label: 'Browser' },
  { name: 'tags', label: 'Tags', rows: 3, hint: 'One tag per line' },
];

/** Creates a ticket, or edits `ticket`. */
export function TicketForm({ ticket = null, notify, onDirty, onSaved, onCancel }) {
  const [initial] = useState(() => (ticket ? toValues(ticket) : EMPTY));
  const [values, setValues] = useState(initial);
  const [autoClassify, setAutoClassify] = useState(false);
  const [errors, setErrors] = useState({});
  const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const form = useRef(null);
  const alive = useAlive();

  const dirty = autoClassify || Object.keys(EMPTY).some((name) => values[name] !== initial[name]);
  useEffect(() => {
    onDirty(dirty);
    return () => onDirty(false);
  }, [dirty, onDirty]);

  function validate(next) {
    const found = validateTicket(next);
    // Stored tags are valid, also if they contain line breaks.
    if (ticket && next.tags === initial.tags) delete found.tags;
    return found;
  }

  function change(name, value) {
    // What is typed during a save would be lost with the form.
    if (busy) return;
    const next = { ...values, [name]: value };
    setValues(next);
    // After the first attempt to save, messages follow the typing.
    if (checked) setErrors({ ...errors, [name]: validate(next)[name] });
  }

  function showErrors(found) {
    setErrors(found);
    const first = FIELDS.find(({ name }) => found[name]);
    if (first) form.current.elements[first.name].focus();
  }

  async function save(event) {
    event.preventDefault();
    if (busy) return;
    setChecked(true);
    const found = validate(values);
    showErrors(found);
    if (Object.keys(found).length) {
      notify('error', 'The ticket was not saved. Correct the marked fields.');
      return;
    }

    setBusy(true);
    try {
      const payload = toPayload(values, ticket);
      const saved = ticket
        ? await updateTicket(ticket.id, payload)
        : await createTicket(payload, autoClassify);
      if (alive.current) onSaved(saved);
      notify('success', ticket ? 'Ticket saved.' : 'Ticket created.');
    } catch (failure) {
      const { byField, others } = splitDetails(failure.details ?? []);
      if (alive.current) showErrors(byField);
      notify('error', [failure.message, ...others].join(' — '));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form ref={form} onSubmit={save} noValidate aria-labelledby="form-title">
      <h1 id="form-title">{ticket ? 'Edit ticket' : 'New ticket'}</h1>
      <p className="hint">Fields marked with * are required.</p>
      <div className="grid">
        {FIELDS.map(({ name, label, required, hint, wide, rows, inputMode, ...options }) => (
          <Field
            key={name}
            id={name}
            label={label}
            required={required}
            hint={hint}
            error={errors[name]}
            className={wide ? 'wide' : ''}
          >
            {(attributes) => {
              const control = {
                ...attributes,
                value: values[name],
                onChange: (event) => change(name, event.target.value),
              };
              if (options.values) {
                const unspecified = options.unspecified && !ticket ? 'Not specified' : undefined;
                return (
                  <Select {...control} values={options.values} empty={options.empty ?? unspecified} />
                );
              }
              if (rows) return <textarea {...control} rows={rows} readOnly={busy} />;
              return (
                <input
                  {...control}
                  type="text"
                  inputMode={inputMode}
                  autoComplete="off"
                  readOnly={busy}
                />
              );
            }}
          </Field>
        ))}
      </div>
      {!ticket && (
        <label className="check">
          <input
            type="checkbox"
            checked={autoClassify}
            onChange={(event) => busy || setAutoClassify(event.target.checked)}
          />{' '}
          Classify automatically; chosen category and priority are kept
        </label>
      )}
      <div className="actions">
        <button type="submit" className="primary" disabled={busy}>
          {busy ? 'Saving…' : ticket ? 'Save changes' : 'Create ticket'}
        </button>
        <button type="button" onClick={onCancel} disabled={busy}>
          Cancel
        </button>
      </div>
    </form>
  );
}
