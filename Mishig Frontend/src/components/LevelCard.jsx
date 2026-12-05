export default function LevelCard({ level, levelLabel, title, detail, access, onClick }) {
  return <button type="button" className={`level-card level-${level}`} onClick={onClick}>
    <span className="level-number" aria-label={`${levelLabel} ${level}`}>{level}</span>
    <span className="level-content"><strong>{title}</strong><span className="level-detail">{detail}</span><span className="level-access">{access}</span></span>
    <svg className="chevron" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="m9 18 6-6-6-6"/></svg>
  </button>;
}
