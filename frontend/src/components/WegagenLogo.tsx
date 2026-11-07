import { useState } from "react";

interface WegagenLogoProps {
  className?: string;
  imageClassName?: string;
}

/** Displays only the owner-supplied artwork; the fallback is a neutral text placeholder. */
export default function WegagenLogo({ className = "", imageClassName = "" }: WegagenLogoProps) {
  const [available, setAvailable] = useState(true);

  return (
    <div className={`flex shrink-0 items-center justify-center overflow-hidden rounded bg-white ${className}`}>
      {available ? (
        <img
          src="/assets/branding/wegagen-bank-logo.png"
          alt="Wegagen Bank"
          className={`h-full w-full object-contain ${imageClassName}`}
          onError={() => setAvailable(false)}
        />
      ) : (
        <span role="img" className="px-2 text-center text-[10px] leading-tight text-ink" aria-label="Official Wegagen Bank logo placeholder">
          Official logo<br />placeholder
        </span>
      )}
    </div>
  );
}
