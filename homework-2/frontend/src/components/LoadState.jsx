export function Loading({ children }) {
  return (
    <p className="state" role="status">
      {children}
    </p>
  );
}

export function LoadError({ error, onRetry, children }) {
  return (
    <div className="state" role="alert">
      <p>{error.message}</p>
      <div className="actions">
        <button type="button" onClick={onRetry}>
          Try again
        </button>
        {children}
      </div>
    </div>
  );
}
