import { useCallback, useEffect, useRef, useState } from 'react';

import { ConfirmDialog } from './components/ConfirmDialog.jsx';
import { ImportPanel } from './components/ImportPanel.jsx';
import { Notification } from './components/Notification.jsx';
import { TicketDetails } from './components/TicketDetails.jsx';
import { TicketForm } from './components/TicketForm.jsx';
import { TicketList } from './components/TicketList.jsx';

const NO_FILTERS = { category: '', priority: '', status: '' };
const NAVIGATION = [
  ['list', 'Tickets'],
  ['create', 'New ticket'],
  ['import', 'Import'],
];

export function App() {
  const [view, setView] = useState({ name: 'list' });
  const [filters, setFilters] = useState(NO_FILTERS);
  const [notice, setNotice] = useState(null);
  const [pending, setPending] = useState(null);
  const dirty = useRef(false);
  const main = useRef(null);
  const shown = useRef(view);
  const visits = useRef(0);

  const setDirty = useCallback((value) => {
    dirty.current = value;
  }, []);
  const notify = useCallback((kind, message) => setNotice({ kind, message }), []);

  const go = useCallback((next) => {
    setNotice(null);
    setPending(null);
    visits.current += 1;
    setView({ ...next, visit: visits.current });
  }, []);

  /** Go to another view, but not away from unsaved changes without asking (D41). */
  function leave(next) {
    if (dirty.current) setPending(next);
    else go(next);
  }

  // A new view starts at its top, also for the keyboard and for screen readers.
  useEffect(() => {
    if (shown.current === view) return;
    shown.current = view;
    main.current.focus();
    window.scrollTo(0, 0);
  }, [view]);

  const toList = () => leave({ name: 'list' });
  const toDetails = (id) => leave({ name: 'details', id });

  return (
    <>
      <header>
        <span className="brand">Support tickets</span>
        <nav aria-label="Main">
          {NAVIGATION.map(([name, label]) => (
            <button
              key={name}
              type="button"
              aria-current={view.name === name ? 'page' : undefined}
              onClick={() => leave({ name })}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>
      <main ref={main} tabIndex={-1}>
        <Notification notice={notice} onDismiss={() => setNotice(null)} />
        {view.name === 'list' && (
          <TicketList
            filters={filters}
            noFilters={NO_FILTERS}
            onFilter={setFilters}
            onOpen={toDetails}
            onCreate={() => leave({ name: 'create' })}
          />
        )}
        {view.name === 'details' && (
          <TicketDetails
            key={view.id}
            id={view.id}
            notify={notify}
            onEdit={(ticket) => leave({ name: 'edit', ticket })}
            onBack={toList}
          />
        )}
        {view.name === 'create' && (
          <TicketForm
            // A new form for every visit, or discarding would keep the values.
            key={view.visit}
            notify={notify}
            onDirty={setDirty}
            onSaved={(ticket) => go({ name: 'details', id: ticket.id })}
            onCancel={toList}
          />
        )}
        {view.name === 'edit' && (
          <TicketForm
            key={view.ticket.id}
            ticket={view.ticket}
            notify={notify}
            onDirty={setDirty}
            onSaved={(ticket) => go({ name: 'details', id: ticket.id })}
            onCancel={() => toDetails(view.ticket.id)}
          />
        )}
        {view.name === 'import' && (
          <ImportPanel
            notify={notify}
            onShowTickets={() => {
              setFilters(NO_FILTERS);
              toList();
            }}
          />
        )}
      </main>
      {pending && (
        <ConfirmDialog
          title="Discard your changes?"
          message="The form has changes that were not saved."
          confirmLabel="Discard changes"
          onConfirm={() => go(pending)}
          onCancel={() => setPending(null)}
        />
      )}
    </>
  );
}
