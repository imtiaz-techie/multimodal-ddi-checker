import FeatureArt from "./FeatureArt.jsx";

// Illustrated page header. `tone` picks the colour theme (see .banner-* in styles.css).
export default function PageBanner({ art, tone = art, kicker, title, children }) {
  return (
    <div className={`page-banner banner-${tone}`}>
      <div className="page-banner-text">
        {kicker && <p className="page-banner-kicker">{kicker}</p>}
        <h1>{title}</h1>
        {children && <p className="page-banner-sub">{children}</p>}
      </div>
      <FeatureArt name={art} className="page-banner-art" />
    </div>
  );
}
