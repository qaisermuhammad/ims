import { NextRequest, NextResponse } from 'next/server';

export function middleware(request: NextRequest) {
  if (process.env.PORTFOLIO_MODE !== 'true' || request.nextUrl.pathname === '/') return NextResponse.next();
  if (request.nextUrl.pathname.startsWith('/api/')) return new NextResponse('API unavailable in portfolio mode', { status: 404 });
  return NextResponse.redirect(new URL('/', request.url));
}

export const config = { matcher: ['/((?!_next/|brand/|product-images/|icons/|manifest.json|sw.js|favicon.ico).*)'] };
