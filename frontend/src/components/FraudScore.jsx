export default function FraudScore({ fraud }) {
  if (!fraud) return null;

  const score   = fraud.fraud_score;       // 0–1
  const pct     = Math.round(score * 100);
  const isFake  = fraud.is_fraudulent;
  const fraudPct = fraud.fraud_pct ?? pct; // fraud_pct from new API

  // Colour: green(120) → yellow(60) → red(0)
  const hue      = Math.round((1 - score) * 120);
  const barColor = `hsl(${hue}, 80%, 45%)`;

  const components = fraud.component_scores || {};
  const labels = {
    text_validation:    'Text Validation',
    format_validation:  'Format Check',
    data_consistency:   'Data Consistency',
    image_quality:      'Image Quality',
    essential_elements: 'Essential Elements',
  };

  return (
    <div className={`fraud-card ${isFake ? 'fake' : 'real'}`}>
      {/* Verdict */}
      <div className="verdict-row">
        <span className={`verdict-badge ${isFake ? 'badge-fake' : 'badge-real'}`}>
          {isFake ? '⚠ FAKE / SUSPICIOUS' : '✓ AUTHENTIC'}
        </span>
        <span className="confidence-label">Fraud probability: {fraudPct}%</span>
      </div>

      {/* Score bar */}
      <div className="score-bar-wrap">
        <div className="score-bar-track">
          <div
            className="score-bar-fill"
            style={{ width: `${pct}%`, background: barColor }}
          />
        </div>
        <span className="score-num" style={{ color: barColor }}>{pct}%</span>
      </div>

      {/* Component breakdown */}
      <div className="components-grid">
        {Object.entries(components).map(([key, val]) => {
          const h = Math.round((1 - val) * 120);
          return (
            <div key={key} className="comp-item">
              <span className="comp-label">{labels[key] || key}</span>
              <div className="comp-bar-track">
                <div
                  className="comp-bar-fill"
                  style={{ width: `${Math.round(val * 100)}%`, background: `hsl(${h},70%,45%)` }}
                />
              </div>
              <span className="comp-val">{Math.round(val * 100)}%</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
