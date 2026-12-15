import { useEffect, useState } from 'react';
import type { ThreadState } from '../lib/trip';

/** The thread's trip context and the user's facts; refetched on thread switch and after each reply. */
export function useThreadState(threadId: string | null, userId: string, isStreaming: boolean) {
  const [state, setState] = useState<ThreadState | null>(null);

  useEffect(() => {
    if (!threadId || isStreaming) return;
    const ctrl = new AbortController();
    fetch(`/api/threads/${encodeURIComponent(threadId)}/state?user_id=${encodeURIComponent(userId)}`, { signal: ctrl.signal })
      .then(r => (r.ok ? r.json() : null))
      .then(setState)
      .catch(() => {});
    return () => ctrl.abort();
  }, [threadId, userId, isStreaming]);

  return state;
}
