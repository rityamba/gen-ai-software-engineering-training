import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Load data and reload it on demand. `load(signal)` must keep its identity until different data
 * is wanted. Data stays visible while it is reloaded; an outdated answer is ignored.
 */
export function useLoad(load) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState({ load: null });

  useEffect(() => {
    const controller = new AbortController();
    const finish = (outcome) => {
      if (!controller.signal.aborted) setResult({ load, attempt, ...outcome });
    };
    load(controller.signal).then(
      (data) => finish({ data }),
      (error) => finish({ error }),
    );
    return () => controller.abort();
  }, [load, attempt]);

  const reload = useCallback(() => setAttempt((number) => number + 1), []);
  const current = result.load === load;
  const loading = !current || result.attempt !== attempt;
  return {
    data: current ? result.data : undefined,
    error: current && !loading ? result.error : undefined,
    loading,
    reload,
  };
}

/** A ref that tells whether the component is still on the page. */
export function useAlive() {
  const alive = useRef(false);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  return alive;
}
