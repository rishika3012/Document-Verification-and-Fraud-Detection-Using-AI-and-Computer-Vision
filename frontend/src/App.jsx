import { useState } from 'react';
import UploadCard from './components/UploadCard';
import ResultCard from './components/ResultCard';
import { analyzeAadhaar } from './api/client';
import './index.css';

export default function App() {
  const [result,  setResult]  = useState(null);
  const [loading, setLoading] = useState(false);
  const [error,   setError]   = useState(null);

  const handleAnalyze = async (file) => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await analyzeAadhaar(file);
      setResult(data);
    } catch (err) {
      setError(err.message || 'Something went wrong. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app">
      <div className="bg-grid" aria-hidden="true" />

      <header className="app-header">
        <div className="header-inner">
          <div className="logo-mark">
            <span className="logo-a">A</span>
          </div>
          <div>
            <h1 className="app-title">Aadhaar Verify</h1>
            <p className="app-subtitle">AI-powered fraud detection · OCR + LLM + CV</p>
          </div>
        </div>
        <div className="header-pills">
          <span className="pill pill-ocr">Tesseract OCR</span>
          <span className="pill pill-llm">LLaMA 3</span>
          <span className="pill pill-cv">Computer Vision</span>
          <span className="pill pill-vh">Verhoeff Check</span>
        </div>
      </header>

      <main className="app-main">
        <div className="left-col">
          <UploadCard onAnalyze={handleAnalyze} loading={loading} />

          <div className="how-it-works">
            <h3>How it works</h3>
            <ol>
              <li><strong>Multi-lang OCR</strong> — Tesseract reads 10 Indian scripts (Hindi, Gujarati, Malayalam…)</li>
              <li><strong>Regex + LLM fusion</strong> — LLaMA 3 corrects OCR noise and fills any missing fields</li>
              <li><strong>Verhoeff checksum</strong> — validates Aadhaar number using UIDAI's official algorithm</li>
              <li><strong>Face detection</strong> — OpenCV checks for a person photo in the card's photo region</li>
              <li><strong>CV format checks</strong> — QR code, Govt. logo, color bands, layout, image quality</li>
              <li><strong>Validity score</strong> — weighted 0–100 across all signals with letter grade</li>
              <li><strong>Fraud score</strong> — separate 0–100 suspicion probability</li>
            </ol>
          </div>
        </div>

        <div className="right-col">
          {error && (
            <div className="error-box">
              <strong>Error:</strong> {error}
            </div>
          )}
          {!result && !error && !loading && (
            <div className="placeholder">
              <div className="placeholder-icon">🪪</div>
              <p>Upload an Aadhaar card image to begin analysis</p>
            </div>
          )}
          {loading && (
            <div className="placeholder">
              <div className="analyzing-spinner" />
              <p>Running OCR + LLM + CV pipeline…</p>
              <small>This may take 10–20 seconds</small>
            </div>
          )}
          {result && <ResultCard result={result} />}
        </div>
      </main>

      <footer className="app-footer">
        Built for Aadhaar fraud detection research · Data is processed server-side and not stored
      </footer>
    </div>
  );
}
