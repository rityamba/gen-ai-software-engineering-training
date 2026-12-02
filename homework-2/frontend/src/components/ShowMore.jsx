import { useState } from 'react';

const STEP = 100;

/** Put a long list on the page in steps (D40). `children` receives the visible items. */
export function ShowMore({ items, children }) {
  const [count, setCount] = useState(STEP);
  const visible = items.slice(0, count);
  return (
    <>
      {children(visible)}
      {items.length > STEP && (
        <p className="more">
          <span role="status">
            Showing {visible.length} of {items.length}
          </span>
          {visible.length < items.length && (
            <button type="button" onClick={() => setCount(count + STEP)}>
              Show more
            </button>
          )}
        </p>
      )}
    </>
  );
}
