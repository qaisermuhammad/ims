'use client';

import type { ReactNode } from 'react';
import { Button, Card, Spinner, Text } from '@fluentui/react-components';
import { ArrowSyncRegular, BoxRegular, WarningRegular } from '@fluentui/react-icons';
import type { ApiDataResult } from '@/hooks/useApiData';

export function PageStates<T>({ state, children, emptyTitle, emptyBody, emptyAction }: {
  state: ApiDataResult<T>;
  children: ReactNode;
  emptyTitle: string;
  emptyBody: string;
  emptyAction?: ReactNode;
}) {
  if (state.status === 'data') return <>{children}</>;
  if (state.status === 'loading') {
    return <Card className="state-card state-card--loading" aria-live="polite">
      <Spinner size="medium" label="Loading your latest data" />
      <div className="skeleton-stack" aria-hidden="true"><span /><span /><span /></div>
    </Card>;
  }
  if (state.status === 'error') {
    return <Card className="state-card state-card--error" role="alert">
      <WarningRegular className="state-icon state-icon--error" />
      <Text size={500} weight="semibold">We couldn’t load this view</Text>
      <Text>{state.message}</Text>
      <Button appearance="primary" icon={<ArrowSyncRegular />} onClick={state.reload}>Try again</Button>
    </Card>;
  }
  return <Card className="state-card state-card--empty">
    <BoxRegular className="state-icon" />
    <Text size={500} weight="semibold">{emptyTitle}</Text>
    <Text>{emptyBody}</Text>
    {emptyAction}
  </Card>;
}
