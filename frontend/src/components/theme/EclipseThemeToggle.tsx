import { useId, useLayoutEffect, useRef } from "react";
import { bindEclipse, type EclipseSpeed } from "./eclipse";

// The same disc supplies sunlight and moonlight. The black circle subtracts
// from its alpha via a luminance mask, leaving real glass inside the crescent.
function CelestialIcon() {
  const id = useId();
  return (
    <svg className="eclipseSky" viewBox="-12 -12 24 24" fill="none">
      <defs>
        <mask
          id={id}
          maskUnits="userSpaceOnUse"
          x="-12"
          y="-12"
          width="24"
          height="24"
        >
          <rect x="-12" y="-12" width="24" height="24" fill="white" />
          <circle className="occult" r="9.8" fill="black" />
        </mask>
        <radialGradient id={id + "-halo"}>
          <stop offset=".42" stopColor="#ffeaac" />
          <stop offset=".54" stopColor="#ffb731" stopOpacity=".75" />
          <stop offset=".74" stopColor="#ee8624" stopOpacity=".22" />
          <stop offset="1" stopColor="#ffad30" stopOpacity="0" />
        </radialGradient>
        <radialGradient id={id + "-sun"} cx=".39" cy=".34" r=".68">
          <stop stopColor="#fff" />
          <stop offset=".72" stopColor="#fff4ce" />
          <stop offset="1" stopColor="#ffc263" />
        </radialGradient>
      </defs>
      <g
        className="sunRays"
        stroke="#fff9dd"
        strokeWidth="1.8"
        strokeLinecap="round"
      >
        {Array.from({ length: 8 }, (_, i) => (
          <path key={i} d="M0 -8.3V-11" transform={`rotate(${i * 45})`} />
        ))}
      </g>
      <circle className="corona" r="20" fill={`url(#${id}-halo)`} />
      <circle className="umbra" r="9.15" fill="#090d16" />
      <g className="orb" mask={`url(#${id})`}>
        <circle r="9.4" fill={`url(#${id}-sun)`} />
        <circle r="9.4" fill="#f6fbff" opacity="var(--night)" />
      </g>
      <circle className="corona" r="9.25" stroke="#ffe5a5" strokeWidth="1.1" />
      <g className="diamond" fill="white">
        <circle cx="6.6" cy="-6.6" r="1.5" />
        <path d="M6.6-12 7.3-7.3 11-6.6 7.3-5.9 6.6-2 5.9-5.9 2-6.6 5.9-7.3Z" />
      </g>
    </svg>
  );
}

export function EclipseThemeToggle({ speed }: { speed?: EclipseSpeed }) {
  const button = useRef<HTMLButtonElement>(null);
  useLayoutEffect(() => bindEclipse(button.current!, speed), [speed]);
  return (
    <button
      ref={button}
      type="button"
      role="switch"
      aria-label="Dark mode"
      aria-checked={false}
      className="themeSwitch"
      onClick={() => document.dispatchEvent(new Event("nexus-theme"))}
    >
      <span className="eclipseTrack" aria-hidden="true">
        <span>Dark</span>
        <span>Light</span>
      </span>
      <span className="eclipseRail" aria-hidden="true">
        <span className="eclipseGlass">
          <span className="eclipseLens" />
          <CelestialIcon />
        </span>
      </span>
    </button>
  );
}
