import { useCallback } from 'react';

import { listTickets } from '../api/client.js';
import { useLoad } from '../hooks.js';
import { Badge, Time } from './Badge.jsx';
import { Filters } from './Filters.jsx';
import { LoadError, Loading } from './LoadState.jsx';
import { ShowMore } from './ShowMore.jsx';

const COLUMNS = ['Subject', 'Customer', 'Category', 'Priority', 'Status', 'Assigned to', 'Created'];

export function TicketList({ filters, noFilters, onFilter, onOpen, onCreate }) {
  const load = useCallback((signal) => listTickets(filters, signal), [filters]);
  const { data: tickets, error, loading, reload } = useLoad(load);
  const filtered = Object.values(filters).some(Boolean);

  return (
    <section aria-labelledby="list-title">
      <div className="title">
        <h1 id="list-title">Tickets</h1>
        <button type="button" onClick={reload} disabled={loading}>
          Refresh
        </button>
      </div>
      <Filters filters={filters} onChange={onFilter} />
      {loading && <Loading>Loading tickets…</Loading>}
      {error && <LoadError error={error} onRetry={reload} />}
      {tickets?.length === 0 && (
        <div className="state">
          <p>{filtered ? 'No tickets match these filters.' : 'There are no tickets yet.'}</p>
          {filtered ? (
            <button type="button" onClick={() => onFilter(noFilters)}>
              Clear filters
            </button>
          ) : (
            <button type="button" onClick={onCreate}>
              Create a ticket
            </button>
          )}
        </div>
      )}
      {tickets?.length > 0 && (
        <>
          <p className="count">
            {tickets.length} {tickets.length === 1 ? 'ticket' : 'tickets'}
          </p>
          <ShowMore items={tickets}>
            {(visible) => <Table tickets={visible} onOpen={onOpen} />}
          </ShowMore>
        </>
      )}
    </section>
  );
}

// Explicit roles: on small screens CSS shows the rows as cards, which would remove the semantics.
function Table({ tickets, onOpen }) {
  return (
    <table role="table" className="tickets" aria-labelledby="list-title">
      <thead role="rowgroup">
        <tr role="row">
          {COLUMNS.map((name) => (
            <th key={name} role="columnheader" scope="col">
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody role="rowgroup">
        {tickets.map((ticket) => {
          const cells = [
            <button key="open" type="button" className="link" onClick={() => onOpen(ticket.id)}>
              {ticket.subject}
            </button>,
            ticket.customer_name,
            <Badge key="category" value={ticket.category} />,
            <Badge key="priority" value={ticket.priority} />,
            <Badge key="status" value={ticket.status} />,
            ticket.assigned_to ?? '—',
            <Time key="created" value={ticket.created_at} />,
          ];
          return (
            <tr role="row" key={ticket.id}>
              {cells.map((cell, index) => (
                <td role="cell" key={COLUMNS[index]} data-label={COLUMNS[index]}>
                  {cell}
                </td>
              ))}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
