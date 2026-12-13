'use client';

import Link from 'next/link';
import { BrandLogo } from '@/components/BrandLogo';
import { useRouter } from 'next/navigation';
import { useState, useEffect, type FormEvent } from 'react';
import { Button, Card, Field, Input, MessageBar, Text } from '@fluentui/react-components';
import { ArrowRightRegular, BuildingRetailRegular, LockClosedRegular } from '@fluentui/react-icons';
import { useAuth } from '@/components/AuthProvider';

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setReady(true);
    if (new URLSearchParams(window.location.search).get('passwordReset') === '1') {
      setNotice('Your password has been reset. Sign in with your new password.');
    }
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await login({ email: email.trim(), password });
      router.replace('/');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Sign in failed. Please try again.');
    } finally {
      setBusy(false);
    }
  }

  return <main className="auth-layout">
    <section className="auth-brand-panel">
      <Link href="/" className="brand-lockup brand-lockup--light"><BrandLogo light /></Link>
      <div className="auth-brand-copy">
        <Text className="eyebrow"><span className="eyebrow-dot" /> PAKISTAN TRADE DESK</Text>
        <h1>Good trade starts with a clear view.</h1>
        <p>One calm workspace for everyday essentials, counter sales and trusted customer accounts.</p>
      </div>
      <Text className="auth-brand-foot" size={200}>Retail &amp; wholesale · PKR</Text>
    </section>
    <Card className="auth-card">
      <BuildingRetailRegular className="auth-icon" />
      <Text as="h2" size={700} weight="semibold">Welcome back</Text>
      <Text className="muted-copy">Sign in to your Ijaz &amp; Co trade desk.</Text>
      {error && <MessageBar intent="error">{error}</MessageBar>}
      {notice && <MessageBar intent="success">{notice}</MessageBar>}
      <form className="auth-form login-form" onSubmit={submit}>
        <Field label="Email address" required>
          <Input disabled={!ready} type="email" autoComplete="username" placeholder="Enter your email here" value={email} onChange={(event) => setEmail(event.target.value)} required maxLength={254} />
        </Field>
        <div className="login-password-row">
          <Field label="Password" required>
            <Input disabled={!ready} type="password" autoComplete="current-password" placeholder="Enter your password here" value={password} onChange={(event) => setPassword(event.target.value)} required />
          </Field>
        </div>
        <Button type="submit" appearance="primary" icon={<ArrowRightRegular />} iconPosition="after" disabled={busy || !ready}>
          {busy ? 'Signing in…' : 'Sign in'}
        </Button>
      </form>
      <Link href="/reset-password" className="login-reset-link">
        <LockClosedRegular /> Forgot password?
      </Link>
      <DividerLine />
      <Text size={300}>New to Ijaz &amp; Co?</Text>
      <Button as="a" href="/create-account" appearance="secondary" className="create-account-button">
        Create account
      </Button>
    </Card>
  </main>;
}

function DividerLine() {
  return <div className="auth-divider"><span />or<span /></div>;
}
