/** Both regions are always on the page, or screen readers would miss the first message. */
export function Notification({ notice, onDismiss }) {
  const box = notice && (
    <div className={`notice notice-${notice.kind}`}>
      <span>{notice.message}</span>
      <button type="button" className="link" onClick={onDismiss}>
        Dismiss
      </button>
    </div>
  );
  return (
    <div className="notices">
      <div role="status">{notice?.kind === 'success' && box}</div>
      <div role="alert">{notice?.kind === 'error' && box}</div>
    </div>
  );
}
