import { CheckCircle, XCircle, ChevronDown, ChevronUp, User, AlertCircle } from 'lucide-react';
import { useState } from 'react';
import FraudScore from './FraudScore';
import ValidityScore from './ValidityScore';

// ── Small reusable atoms ──────────────────────────────────────────────────────
const Check = ({ ok, label, warn = false }) => (
  <div className="check-row">
    {ok
      ? <CheckCircle size={16} className="icon-ok" />
      : warn
        ? <AlertCircle size={16} className="icon-warn" />
        : <XCircle size={16} className="icon-fail" />
    }
    <span>{label}</span>
  </div>
);

const Field = ({ label, value }) => {
  if (value === null || value === undefined || value === '') return null;
  return (
    <div className="field-row">
      <span className="field-label">{label}</span>
      <span className="field-value">{value}</span>
    </div>
  );
};

const Badge = ({ ok, label }) => (
  <span className={`inline-badge ${ok ? 'badge-ok' : 'badge-fail'}`}>{label}</span>
);

// ── Main component ────────────────────────────────────────────────────────────
export default function ResultCard({ result }) {
  const [showRaw, setShowRaw] = useState(false);

  const {
    extracted_fields,
    aadhaar_validation,
    format,
    face,
    text_signals,
    validity,
    fraud,
    raw_ocr,
    llm_notes,
  } = result;

  const ef = extracted_fields || {};

  return (
    <div className="result-card">

      {/* ── 1. Fraud verdict + score ── */}
      <FraudScore fraud={fraud} />

      {/* ── 2. Validity score ── */}
      <ValidityScore validity={validity} />

      {/* ── 3. Extracted Information ── */}
      <section className="section">
        <h3 className="section-title">Extracted Information</h3>
        <div className="fields-grid">
          <Field label="Name"            value={ef.name} />
          <Field label="Name (Regional)" value={ef.name_local} />
          <Field label="Date of Birth"   value={ef.dob} />
          <Field label="Gender"          value={ef.gender} />
          <Field label="Aadhaar No."     value={ef.aadhaar_number} />
          <Field label="VID"             value={ef.vid} />
          <Field label="Address"         value={ef.address_snippet} />
          <Field label="Language"        value={ef.language} />
        </div>

        {llm_notes && (
          <div className="llm-notes">
            <AlertCircle size={14} />
            <span>{llm_notes}</span>
          </div>
        )}
      </section>

      {/* ── 4. Aadhaar Number Validation ── */}
      <section className="section">
        <h3 className="section-title">Aadhaar Number Validation</h3>
        <div className="aadhaar-validation-grid">
          <div className="aval-item">
            <span className="aval-label">Number Found</span>
            <Badge ok={aadhaar_validation?.number_found} label={aadhaar_validation?.number_found ? 'YES' : 'NO'} />
          </div>
          <div className="aval-item">
            <span className="aval-label">Format Valid</span>
            <Badge ok={aadhaar_validation?.format_valid} label={aadhaar_validation?.format_valid ? 'PASS' : 'FAIL'} />
          </div>
          <div className="aval-item">
            <span className="aval-label">Verhoeff Checksum</span>
            <Badge ok={aadhaar_validation?.verhoeff_valid} label={aadhaar_validation?.verhoeff_valid ? 'PASS' : 'FAIL'} />
          </div>
          <div className="aval-item">
            <span className="aval-label">Overall</span>
            <Badge ok={aadhaar_validation?.fully_valid} label={aadhaar_validation?.fully_valid ? 'VALID' : 'INVALID'} />
          </div>
        </div>
        {aadhaar_validation?.number_found && !aadhaar_validation?.verhoeff_valid && (
          <p className="aval-hint">
            ⚠ Verhoeff checksum failed — number may be tampered or misread by OCR.
          </p>
        )}
      </section>

      {/* ── 5. Face Detection ── */}
      <section className="section">
        <h3 className="section-title">Photo / Face Detection</h3>
        <div className="face-card">
          <div className="face-icon-wrap">
            <User size={28} className={face?.detected ? 'face-icon-ok' : 'face-icon-fail'} />
          </div>
          <div className="face-info">
            <p className="face-status">
              {face?.detected
                ? `Face detected (${face.count} found)`
                : 'No face detected in photo region'}
            </p>
            {face?.detected && (
              <div className="face-conf-wrap">
                <span className="face-conf-label">Confidence</span>
                <div className="comp-bar-track" style={{ flex: 1 }}>
                  <div
                    className="comp-bar-fill"
                    style={{
                      width: `${Math.round((face.confidence || 0) * 100)}%`,
                      background: `hsl(${Math.round((face.confidence || 0) * 120)}, 70%, 45%)`
                    }}
                  />
                </div>
                <span className="face-conf-val">{Math.round((face.confidence || 0) * 100)}%</span>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* ── 6. Document Format Checks ── */}
      <section className="section">
        <h3 className="section-title">Document Format Checks</h3>
        <div className="checks-grid">
          <Check ok={format?.qr_detected}    label="QR Code Present" />
          <Check ok={format?.logo_detected}  label="Govt. Logo Detected" />
          <Check ok={format?.proper_layout}  label="Card Layout Valid" />
          <Check ok={format?.security_band}  label="Security Color Band" />
          <Check
            ok={(format?.quality_score || 0) > 0.3}
            label={`Image Quality: ${Math.round((format?.quality_score || 0) * 100)}%`}
          />
          <Check
            ok={(text_signals?.essential_count || 0) >= 2}
            label={`Essential Text: ${text_signals?.essential_count || 0}/4 found`}
          />
          <Check ok={aadhaar_validation?.verhoeff_valid} label="Verhoeff Checksum" />
          <Check ok={face?.detected} warn={!face?.detected} label="Person Photo Present" />
        </div>
      </section>

      {/* ── 7. Raw OCR toggle ── */}
      <section className="section">
        <button className="toggle-btn" onClick={() => setShowRaw(v => !v)}>
          {showRaw ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          Raw OCR Text
        </button>
        {showRaw && (
          <div className="raw-ocr">
            <p className="raw-label">English OCR:</p>
            <pre className="raw-pre">{raw_ocr?.text_eng || '(empty)'}</pre>
            <p className="raw-label">Bilingual OCR:</p>
            <pre className="raw-pre">{raw_ocr?.text_bilingual || '(empty)'}</pre>
          </div>
        )}
      </section>
    </div>
  );
}
