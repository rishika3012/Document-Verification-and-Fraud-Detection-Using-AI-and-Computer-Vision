// ValidityScore — shows the weighted 0-100 validity score with grade and field breakdown
export default function ValidityScore({ validity }) {
  if (!validity) return null;

  const score  = validity.score;   // 0–100
  const grade  = validity.grade;   // A B C D
  const fields = validity.field_scores || {};

  // Grade colour
  const gradeColor = { A: '#22c55e', B: '#86efac', C: '#f59e0b', D: '#ef4444' }[grade] || '#94a3b8';

  // Bar colour: green → yellow → red
  const hue      = Math.round((score / 100) * 120);
  const barColor = `hsl(${hue}, 75%, 45%)`;

  const fieldLabels = {
    aadhaar_verhoeff:  'Verhoeff Checksum',
    aadhaar_format:    'Aadhaar Format',
    name_present:      'Name Extracted',
    dob_present:       'DOB Extracted',
    gender_present:    'Gender Extracted',
    face_detected:     'Face Detected',
    qr_present:        'QR Code',
    logo_present:      'Govt. Logo',
    security_band:     'Security Band',
    layout_valid:      'Card Layout',
    govt_text:         'Govt. Text',
  };

  return (
    <div className="validity-card">
      {/* Header row */}
      <div className="validity-header">
        <div>
          <p className="validity-title">Document Validity Score</p>
          <p className="validity-sub">Weighted across all extracted signals</p>
        </div>
        <div className="grade-circle" style={{ borderColor: gradeColor, color: gradeColor }}>
          {grade}
        </div>
      </div>

      {/* Big score bar */}
      <div className="score-bar-wrap" style={{ marginBottom: 16 }}>
        <div className="score-bar-track">
          <div
            className="score-bar-fill"
            style={{ width: `${score}%`, background: barColor }}
          />
        </div>
        <span className="score-num" style={{ color: barColor }}>{score}%</span>
      </div>

      {/* Field breakdown — compact dot grid */}
      <div className="validity-breakdown">
        {Object.entries(fields).map(([key, val]) => {
          const dotColor = val >= 0.8 ? '#22c55e' : val >= 0.4 ? '#f59e0b' : '#ef4444';
          return (
            <div key={key} className="vfield-item">
              <span
                className="vfield-dot"
                style={{ background: dotColor }}
                title={`${Math.round(val * 100)}%`}
              />
              <span className="vfield-label">{fieldLabels[key] || key}</span>
              <span className="vfield-val">{Math.round(val * 100)}%</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
