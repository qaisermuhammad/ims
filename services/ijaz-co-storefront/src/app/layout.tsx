import type { Metadata } from 'next';
import { Providers } from '@/components/Providers';
import { AppShell } from '@/components/AppShell';
import { PortfolioShowcase } from '@/components/PortfolioShowcase';
import './globals.css';
import './portfolio.css';

export const metadata: Metadata = {
  title: 'Ijaz & Co · Trade desk',
  description: 'Retail and verified wholesale essentials, inventory, POS and Udhaar accounts.',
  manifest: '/manifest.json',
  icons: { icon: '/brand/ijaz-mark.svg', apple: '/brand/ijaz-mark.svg' },
  appleWebApp: { capable: true, title: 'Ijaz & Co', statusBarStyle: 'default' }
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  if (process.env.PORTFOLIO_MODE === 'true') {
    return <html lang="en"><body><PortfolioShowcase /></body></html>;
  }
  return <html lang="en">
    <body><Providers><AppShell>{children}</AppShell></Providers></body>
  </html>;
}
