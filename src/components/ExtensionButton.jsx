import { useEffect, useRef, useState } from 'react';
import { PuzzleIcon } from './Icons';
import './ExtensionButton.css';

// The extension isn't on the Chrome Web Store yet, so this explains how to
// install it from the repository ("Load unpacked") and links to the guide.
const GUIDE_URL = 'https://github.com/ZackHopper07/Domain_Expansion/tree/main/extension';
export default function ExtensionButton() {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef(null);
  const buttonRef = useRef(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    const onClick = (e) => {
      if (!wrapRef.current?.contains(e.target)) setOpen(false);
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('pointerdown', onClick);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('pointerdown', onClick);
    };
  }, [open]);

  return (
    <div className="ext-btn-wrap" ref={wrapRef}>
      <button
        ref={buttonRef}
        type="button"
        className="btn ext-btn"
        aria-label="Install Chrome extension"
        title="Install Chrome extension"
        aria-expanded={open}
        aria-controls="ext-install"
        onClick={() => setOpen((o) => !o)}
      >
        <PuzzleIcon size={18} />
        <span>Install Chrome extension</span>
        <span className="soon-badge">Beta</span>
      </button>

      {open && (
        <div id="ext-install" className="ext-pop" role="region" aria-label="Install the Chrome extension">
          <span className="ext-pop-icon" aria-hidden="true">
            <PuzzleIcon size={22} />
          </span>
          <div>
            <p className="ext-pop-title">Check prices from any page</p>
            <p>Search from your toolbar, or right-click a name on any page.</p>
            <ol className="ext-steps">
              <li>Download the project from GitHub and unzip it.</li>
              <li>
                In Chrome, open <code>chrome://extensions</code> and turn on Developer mode.
              </li>
              <li>
                Click <strong>Load unpacked</strong> and pick the <code>extension</code> folder.
              </li>
            </ol>
            <a className="ext-guide" href={GUIDE_URL} target="_blank" rel="noopener noreferrer">
              Open the install guide
            </a>
          </div>
        </div>
      )}
    </div>
  );
}
