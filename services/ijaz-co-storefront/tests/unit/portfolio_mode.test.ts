import { afterEach, describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { createElement } from 'react';
import { NextRequest } from 'next/server';
import { PortfolioShowcase } from '@/components/PortfolioShowcase';
import { middleware } from '@/middleware';

const originalMode = process.env.PORTFOLIO_MODE;
afterEach(() => {
  if (originalMode === undefined) delete process.env.PORTFOLIO_MODE;
  else process.env.PORTFOLIO_MODE = originalMode;
});

describe('public portfolio mode', () => {
  it('labels the preview as illustrative and discloses the missing live backend', () => {
    const html = renderToStaticMarkup(createElement(PortfolioShowcase));
    expect(html).toContain('ILLUSTRATIVE PREVIEW');
    expect(html).toContain('separately deployed API and database');
    expect(html).toContain('no transaction is submitted');
    expect(html).not.toContain('href="/login"');
  });

  it('redirects application pages and denies API paths in portfolio mode', () => {
    process.env.PORTFOLIO_MODE = 'true';
    const login = middleware(new NextRequest('https://example.test/login'));
    expect(login.status).toBe(307);
    expect(login.headers.get('location')).toBe('https://example.test/');
    const api = middleware(new NextRequest('https://example.test/api/auth/me'));
    expect(api.status).toBe(404);
    expect(middleware(new NextRequest('https://example.test/')).status).toBe(200);
  });

  it('leaves normal application routes available outside portfolio mode', () => {
    delete process.env.PORTFOLIO_MODE;
    expect(middleware(new NextRequest('https://example.test/login')).status).toBe(200);
  });
});
