import { useState, useRef } from 'react';
import { Upload, ImagePlus, X } from 'lucide-react';

export default function UploadCard({ onAnalyze, loading }) {
  const [file, setFile]       = useState(null);
  const [preview, setPreview] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef();

  const handleFile = (f) => {
    if (!f) return;
    const allowed = ['image/jpeg', 'image/png', 'image/webp', 'image/bmp', 'image/tiff'];
    if (!allowed.includes(f.type)) {
      alert('Please upload a JPG, PNG, WebP, BMP, or TIFF image.');
      return;
    }
    setFile(f);
    setPreview(URL.createObjectURL(f));
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    handleFile(e.dataTransfer.files[0]);
  };

  const clear = () => {
    setFile(null);
    setPreview(null);
    if (inputRef.current) inputRef.current.value = '';
  };

  return (
    <div className="upload-card">
      <div className="upload-header">
        <div className="upload-icon-wrap">
          <ImagePlus size={28} />
        </div>
        <div>
          <h2>Upload Aadhaar Card</h2>
          <p>Supports JPG, PNG, WebP · Max 10 MB</p>
        </div>
      </div>

      {!preview ? (
        <div
          className={`drop-zone ${dragOver ? 'drag-over' : ''}`}
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleDrop}
        >
          <Upload size={40} strokeWidth={1.5} />
          <p className="drop-primary">Drop your image here</p>
          <p className="drop-secondary">or click to browse</p>
          <input
            ref={inputRef}
            type="file"
            accept="image/*"
            style={{ display: 'none' }}
            onChange={(e) => handleFile(e.target.files[0])}
          />
        </div>
      ) : (
        <div className="preview-wrap">
          <img src={preview} alt="Preview" className="preview-img" />
          <button className="clear-btn" onClick={clear} title="Remove">
            <X size={16} />
          </button>
        </div>
      )}

      <button
        className={`analyze-btn ${loading ? 'loading' : ''}`}
        disabled={!file || loading}
        onClick={() => onAnalyze(file)}
      >
        {loading ? (
          <>
            <span className="spinner" />
            Analyzing…
          </>
        ) : (
          <>
            <Upload size={18} />
            Analyze Document
          </>
        )}
      </button>
    </div>
  );
}
