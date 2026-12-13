const features = [
  { number: '01', title: 'Counter sales', body: 'Barcode and SKU lookup, stock checks, cashier attribution, offline queueing, and receipt archives.' },
  { number: '02', title: 'Customer accounts', body: 'Registered customers, Udhaar limits, partial cash payments, and stored customer funds.' },
  { number: '03', title: 'Inventory and suppliers', body: 'Stock adjustments, supplier receiving, purchase history, and role based staff access.' }
];

export function PortfolioShowcase() {
  return <div className="portfolio-site">
    <header className="portfolio-header">
      <a className="portfolio-wordmark" href="#top" aria-label="Ijaz & Co project overview"><span className="portfolio-mark">I</span><span>IJAZ &amp; CO <small>MANAGEMENT SYSTEM</small></span></a>
      <nav aria-label="Project sections"><a href="#overview">Overview</a><a href="#system">System</a><a href="#quality">Quality</a></nav>
      <span className="portfolio-header-note">PORTFOLIO SHOWCASE</span>
    </header>

    <main id="top">
      <section className="portfolio-hero" aria-labelledby="portfolio-title">
        <div className="portfolio-hero-copy">
          <div className="portfolio-kicker"><span className="portfolio-kicker-line" /> FULL STACK SOFTWARE PROJECT</div>
          <h1 id="portfolio-title">A modern trade desk for everyday retail.</h1>
          <p>One system for point of sale, stock, supplier purchases, and customer credit. Built for a Pakistan retail workflow with a Next.js interface and Django API.</p>
          <div className="portfolio-hero-actions"><a className="portfolio-button" href="#system">Explore the system <span aria-hidden="true">↗</span></a><a className="portfolio-text-link" href="#quality">See test evidence <span aria-hidden="true">→</span></a></div>
          <p className="portfolio-disclosure">This hosted page is a static project showcase. Live sales, accounts, and payments require the separately deployed API and database.</p>
        </div>
        <div className="portfolio-preview" aria-label="Illustrative point of sale interface preview">
          <div className="portfolio-preview-top"><span><i /> IJAZ &amp; CO / POS</span><span>ILLUSTRATIVE PREVIEW</span></div>
          <div className="portfolio-preview-main">
            <div className="portfolio-preview-left">
              <div className="portfolio-preview-label">SALES TERMINAL <span>· SAMPLE DATA</span></div>
              <h2>New sale</h2>
              <div className="portfolio-preview-search">⌕ <span>Search item or scan barcode</span><kbd>ENTER ↵</kbd></div>
              <div className="portfolio-preview-table"><div className="portfolio-preview-row portfolio-preview-heading"><span>ITEM</span><span>QTY</span><span>AMOUNT</span></div><div className="portfolio-preview-row"><span>Rice · 5 kg bag<small>Grocery</small></span><span>1</span><strong>PKR 1,800</strong></div><div className="portfolio-preview-row"><span>Cooking oil · 1 L<small>Essentials</small></span><span>2</span><strong>PKR 1,280</strong></div></div>
              <div className="portfolio-preview-total"><span>Sale total</span><strong>PKR 3,080</strong></div>
            </div>
            <div className="portfolio-preview-right"><span className="portfolio-preview-label">PAYMENT</span><div className="portfolio-preview-method">Cash <span>✓</span></div><div className="portfolio-preview-method">Customer account <span>→</span></div><div className="portfolio-preview-stat"><span>Cash received</span><strong>PKR 3,080</strong></div><div className="portfolio-preview-fake-button">Complete sale <span>→</span></div><small>Static illustration · no transaction is submitted</small></div>
          </div>
        </div>
      </section>

      <section id="overview" className="portfolio-section portfolio-overview" aria-labelledby="overview-title"><div className="portfolio-section-heading"><span>01 / OVERVIEW</span><h2 id="overview-title">Business workflows in one place.</h2><p>The repository contains the application source, API contract, automated tests, and deployment documentation.</p></div><div className="portfolio-feature-grid">{features.map((feature) => <article key={feature.number} className="portfolio-feature"><span>{feature.number} /</span><h3>{feature.title}</h3><p>{feature.body}</p></article>)}</div></section>

      <section id="system" className="portfolio-section portfolio-system" aria-labelledby="system-title"><div><span className="portfolio-section-index">02 / SYSTEM</span><h2 id="system-title">Designed across the whole stack.</h2><p>The frontend and backend are separate services. Financial and inventory rules are checked by the API before transactions are saved.</p></div><div className="portfolio-stack"><div><span>FRONTEND</span><strong>Next.js · React · TypeScript</strong></div><div><span>BACKEND</span><strong>Django · PostgreSQL</strong></div><div><span>BACKGROUND WORK</span><strong>Scheduled credit worker</strong></div><div><span>CONTRACT</span><strong>OpenAPI specification</strong></div></div></section>

      <section id="quality" className="portfolio-section portfolio-quality" aria-labelledby="quality-title"><span className="portfolio-section-index">03 / QUALITY</span><h2 id="quality-title">Tested workflows, documented limits.</h2><p>Unit, integration, API security, frontend, and worker checks are included in the repository. The latest recorded local run passed those checks and production builds. Browser E2E and PostgreSQL gates were blocked by an unavailable Docker engine, and business acceptance remains pending.</p><div className="portfolio-quality-note">Read the repository&apos;s <code>docs/testing/results-2026-12-12.md</code> and <code>docs/testing/acceptance.md</code> for exact results and open checks.</div></section>
    </main>
    <footer className="portfolio-footer"><span>IJAZ &amp; CO · PROJECT SHOWCASE</span><span>Built as a full stack retail management project</span></footer>
  </div>;
}
