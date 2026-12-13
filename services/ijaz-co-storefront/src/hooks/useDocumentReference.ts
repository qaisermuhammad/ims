'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '@/api';

// A server-reserved draft number survives failed submission attempts.
export function useDocumentReference(prefix: string) {
  const [reference, setReference] = useState('');
  const [error, setError] = useState('');
  const started = useRef(false);
  const pending = useRef(false);
  const renew = useCallback(async () => {
    if (pending.current) return;
    pending.current = true;
    setReference(''); setError('');
    try { setReference(await api.reserveDocumentNumber(prefix === 'CR' ? 'RECEIPT' : 'PAYMENT')); }
    catch { setError('Could not assign a number. Retry before recording this payment.'); }
    finally { pending.current = false; }
  }, [prefix]);
  useEffect(() => { if (!started.current) { started.current = true; void renew(); } }, [renew]);
  return [reference, renew, error] as const;
}
