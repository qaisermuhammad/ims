'use client';

import { useState, type ComponentProps } from 'react';
import { Button, Input } from '@fluentui/react-components';
import { EyeRegular, EyeOffRegular } from '@fluentui/react-icons';

/** Visibility changes only on an explicit button click; typing and validation never reveal it. */
export function PasswordInput(props: Omit<ComponentProps<typeof Input>, 'type' | 'contentAfter'>) {
  const [visible, setVisible] = useState(false);
  return <Input {...props} type={visible ? 'text' : 'password'} contentAfter={
    <Button type="button" appearance="transparent" size="small"
      icon={visible ? <EyeOffRegular /> : <EyeRegular />}
      aria-label={visible ? 'Hide password' : 'Show password'} aria-pressed={visible}
      onClick={() => setVisible((value) => !value)}>{visible ? 'Hide' : 'Show'}</Button>
  } />;
}
