'use client';

import { useCallback, useEffect, useState } from 'react';

export type ApiDataResult<T> =
  | { status: 'loading'; reload: () => void }
  | { status: 'error'; message: string; reload: () => void }
  | { status: 'empty'; reload: () => void }
  | { status: 'data'; data: T; reload: () => void };

export function useApiData<T>(load: () => Promise<T>, isEmpty: (data: T) => boolean): ApiDataResult<T> {
  const [reloadId, setReloadId] = useState(0);
  const [result, setResult] = useState<{ status: 'loading' } | { status: 'error'; message: string } | { status: 'data'; data: T }>({ status: 'loading' });

  useEffect(() => {
    let active = true;
    setResult({ status: 'loading' });
    load().then((data) => {
      if (active) setResult({ status: 'data', data });
    }).catch((error: unknown) => {
      if (active) setResult({ status: 'error', message: error instanceof Error ? error.message : 'Something went wrong.' });
    });
    return () => { active = false; };
  }, [load, reloadId]);

  const reload = useCallback(() => setReloadId((current) => current + 1), []);
  if (result.status === 'loading') return { status: 'loading', reload };
  if (result.status === 'error') return { status: 'error', message: result.message, reload };
  if (isEmpty(result.data)) return { status: 'empty', reload };
  return { status: 'data', data: result.data, reload };
}
