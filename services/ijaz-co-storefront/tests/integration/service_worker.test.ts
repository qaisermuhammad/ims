import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { expect, it, vi } from 'vitest';

function worker() {
  const handlers: Record<string, (event: any) => void> = {};
  const navigate = vi.fn().mockResolvedValue(undefined);
  const cacheStorage = {
    keys: vi.fn().mockResolvedValue(['ijaz-co-shell-v1', 'other-app']),
    delete: vi.fn().mockResolvedValue(true),
    open: vi.fn(),
  };
  runInNewContext(readFileSync(new URL('../../public/sw.js', import.meta.url), 'utf8'), {
    URL,
    caches: cacheStorage,
    self: {
      location: { origin: 'http://localhost:3000' },
      addEventListener: (name: string, handler: (event: any) => void) => { handlers[name] = handler; },
      clients: {
        claim: vi.fn().mockResolvedValue(undefined),
        matchAll: vi.fn().mockResolvedValue([{ url: 'http://localhost:3000/login', navigate }]),
      },
    },
  });
  return { handlers, cacheStorage, navigate };
}

it('lets the network serve login HTML and application bundles', () => {
  const { handlers, cacheStorage } = worker();
  for (const [path, destination, mode] of [
    ['/login', 'document', 'navigate'],
    ['/_next/static/chunks/app/login/page.js', 'script', 'cors'],
    ['/_next/static/css/app/layout.css', 'style', 'cors'],
  ]) {
    const respondWith = vi.fn();
    handlers.fetch({ request: { url: `http://localhost:3000${path}`, method: 'GET', destination, mode }, respondWith });
    expect(respondWith).not.toHaveBeenCalled();
  }
  expect(cacheStorage.open).not.toHaveBeenCalled();
});

it('removes the legacy cache and reloads stale tabs without deleting unrelated caches', async () => {
  const { handlers, cacheStorage, navigate } = worker();
  let completion: Promise<void> | undefined;
  handlers.activate({ waitUntil: (promise: Promise<void>) => { completion = promise; } });
  await completion;
  expect(cacheStorage.delete).toHaveBeenCalledExactlyOnceWith('ijaz-co-shell-v1');
  expect(navigate).toHaveBeenCalledExactlyOnceWith('http://localhost:3000/login');
});
