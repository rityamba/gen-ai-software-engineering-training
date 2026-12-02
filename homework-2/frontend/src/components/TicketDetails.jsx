import { useCallback, useState } from 'react';

import { classifyTicket, deleteTicket, getTicket } from '../api/client.js';
import { useAlive, useLoad } from '../hooks.js';
import { label, percent } from '../options.js';
import { Badge, Time } from './Badge.jsx';
import { ClassificationResult } from './ClassificationResult.jsx';
import { ConfirmDialog } from './ConfirmDialog.jsx';
import { LoadError, Loading } from './LoadState.jsx';

export function TicketDetails({ id, notify, onEdit, onBack }) {
  const load = useCallback((signal) => getTicket(id, signal), [id]);
  const { data: ticket, error, loading, reload } = useLoad(load);
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const alive = useAlive();

  async function run(operation, onSuccess) {
    setBusy(true);
    try {
      onSuccess(await operation());
    } catch (failure) {
      notify('error', failure.message);
    } finally {
      setBusy(false);
    }
  }

  const classify = () =>
    run(
      () => classifyTicket(id),
      ({ category, priority, confidence }) => {
        notify(
          'success',
          `Classified as ${label(category)}, priority ${label(priority)}, ` +
            `confidence ${percent(confidence)}.`,
        );
        reload();
      },
    );

  const remove = () => {
    setConfirming(false);
    run(
      () => deleteTicket(id),
      () => {
        if (alive.current) onBack();
        notify('success', 'Ticket deleted.');
      },
    );
  };

  const back = (
    <button type="button" onClick={onBack}>
      Back to the list
    </button>
  );
  if (error) {
    return (
      <LoadError error={error} onRetry={reload}>
        {back}
      </LoadError>
    );
  }
  if (!ticket) return <Loading>Loading the ticket…</Loading>;

  const { metadata } = ticket;
  return (
    <article aria-labelledby="ticket-title" aria-busy={loading}>
      <div className="title">
        <h1 id="ticket-title">{ticket.subject}</h1>
        <div className="actions">
          {back}
          <button type="button" onClick={() => onEdit(ticket)} disabled={busy || loading}>
            Edit
          </button>
          <button type="button" onClick={classify} disabled={busy}>
            Classify
          </button>
          <button
            type="button"
            className="danger"
            onClick={() => setConfirming(true)}
            disabled={busy}
          >
            Delete
          </button>
        </div>
      </div>
      <p className="badges">
        <Badge value={ticket.category} /> <Badge value={ticket.priority} />{' '}
        <Badge value={ticket.status} />
      </p>
      <p className="description">{ticket.description}</p>

      <div className="columns">
        <section aria-labelledby="details-title">
          <h2 id="details-title">Details</h2>
          <dl className="facts">
            <dt>Customer</dt>
            <dd>{ticket.customer_name}</dd>
            <dt>Customer id</dt>
            <dd>{ticket.customer_id}</dd>
            <dt>Email</dt>
            <dd>{ticket.customer_email}</dd>
            <dt>Category</dt>
            <dd>{label(ticket.category)}</dd>
            <dt>Priority</dt>
            <dd>{label(ticket.priority)}</dd>
            <dt>Status</dt>
            <dd>{label(ticket.status)}</dd>
            <dt>Assigned to</dt>
            <dd>{ticket.assigned_to ?? 'Nobody'}</dd>
            <dt>Tags</dt>
            <dd>{ticket.tags.length ? <Tags tags={ticket.tags} /> : 'None'}</dd>
            <dt>Created</dt>
            <dd>
              <Time value={ticket.created_at} />
            </dd>
            <dt>Updated</dt>
            <dd>
              <Time value={ticket.updated_at} />
            </dd>
            <dt>Resolved</dt>
            <dd>{ticket.resolved_at ? <Time value={ticket.resolved_at} /> : 'Not yet'}</dd>
          </dl>
        </section>
        <div>
          <section aria-labelledby="classification-title">
            <h2 id="classification-title">Classification</h2>
            <ClassificationResult classification={ticket.classification} />
          </section>
          <section aria-labelledby="metadata-title">
            <h2 id="metadata-title">Metadata</h2>
            <dl className="facts">
              <dt>Source</dt>
              <dd>{label(metadata.source)}</dd>
              <dt>Browser</dt>
              <dd>{metadata.browser ?? 'Unknown'}</dd>
              <dt>Device</dt>
              <dd>{metadata.device_type ? label(metadata.device_type) : 'Unknown'}</dd>
              <dt>Ticket id</dt>
              <dd>{ticket.id}</dd>
            </dl>
          </section>
        </div>
      </div>
      {confirming && (
        <ConfirmDialog
          title="Delete this ticket?"
          message="It cannot be restored."
          confirmLabel="Delete ticket"
          onConfirm={remove}
          onCancel={() => setConfirming(false)}
        />
      )}
    </article>
  );
}

function Tags({ tags }) {
  return (
    <ul className="tags">
      {tags.map((tag, index) => (
        <li key={index} className="badge">
          {tag}
        </li>
      ))}
    </ul>
  );
}
