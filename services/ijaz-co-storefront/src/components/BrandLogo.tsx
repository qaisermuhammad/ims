export function BrandLogo({ light = false }: { light?: boolean }) {
  return <span className={`brand-logo${light ? ' brand-logo--light' : ''}`}>
    <img src="/brand/ijaz-mark.svg" width={46} height={46} alt="" className="brand-logo-mark" />
    <span className="brand-logo-type"><strong>Ijaz <span>&amp;</span> Co</strong>
      <span className="brand-logo-caption">Retail &amp; wholesale</span>
    </span>
  </span>;
}
