import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowRight, Mic, Sparkles } from 'lucide-react';

interface IntroSplashProps {
  onComplete: () => void;
  durationMs?: number;
}

export const IntroSplash: React.FC<IntroSplashProps> = ({
  onComplete,
  durationMs = 2200,
}) => {
  const [exiting, setExiting] = useState(false);
  const [imgSrc, setImgSrc] = useState('/dukaansathi_logo.jpg');
  const finishedRef = useRef(false);

  const triggerExit = useCallback(() => {
    if (finishedRef.current) return;
    finishedRef.current = true;
    setExiting(true);
    window.setTimeout(() => {
      onComplete();
    }, 380);
  }, [onComplete]);

  useEffect(() => {
    const prefersReducedMotion =
      typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const holdTime = prefersReducedMotion ? Math.min(450, durationMs) : durationMs;
    const timer = window.setTimeout(() => {
      triggerExit();
    }, holdTime);

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' || e.key === 'Enter' || e.key === ' ') {
        triggerExit();
      }
    };
    window.addEventListener('keydown', onKeyDown);

    return () => {
      window.clearTimeout(timer);
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [durationMs, triggerExit]);

  return (
    <div
      role="status"
      aria-live="polite"
      aria-label="Welcome to DukaanSathi AI"
      data-testid="intro-splash"
      className={`fixed inset-0 z-50 flex flex-col items-center justify-center overflow-hidden bg-gradient-to-br from-[#0F3D21] via-[#166534] to-[#14532D] px-6 text-white transition-all duration-[380ms] ease-out ${
        exiting ? 'opacity-0 -translate-y-3 pointer-events-none' : 'opacity-100 translate-y-0'
      }`}
    >
      {/* Warm ambient background glow accents */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 -left-24 h-80 w-80 rounded-full bg-[#F59E0B]/20 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-28 -right-24 h-96 w-96 rounded-full bg-emerald-300/15 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 opacity-[0.06]"
        style={{
          backgroundImage: 'radial-gradient(#ffffff 1px, transparent 1px)',
          backgroundSize: '26px 26px',
        }}
      />

      {/* Top-right Skip button */}
      <button
        type="button"
        onClick={triggerExit}
        data-testid="intro-splash-skip"
        className="absolute top-5 right-5 sm:top-7 sm:right-8 inline-flex items-center gap-1.5 rounded-full bg-white/15 hover:bg-white/25 border border-white/20 px-4 py-1.5 text-xs font-bold tracking-wide text-white/90 backdrop-blur-sm transition-colors focus:outline-none focus:ring-2 focus:ring-[#F59E0B]"
      >
        <span>Skip</span>
        <ArrowRight className="w-3.5 h-3.5" />
      </button>

      {/* Main Centered Brand Presentation */}
      <div className="relative z-10 flex flex-col items-center text-center max-w-md w-full">
        {/* Emblem with gentle sonic ripples */}
        <div className="relative flex items-center justify-center mb-7 animate-splash-logo">
          <span
            aria-hidden="true"
            className="absolute h-32 w-32 sm:h-36 sm:w-36 rounded-3xl border-2 border-[#F59E0B]/50 animate-sonic-ripple pointer-events-none"
          />
          <span
            aria-hidden="true"
            className="absolute h-32 w-32 sm:h-36 sm:w-36 rounded-3xl border border-emerald-200/40 animate-sonic-ripple-delayed pointer-events-none"
          />
          <div className="relative h-28 w-28 sm:h-32 sm:w-32 rounded-3xl overflow-hidden bg-white shadow-2xl shadow-black/30 ring-4 ring-[#F59E0B]/70 animate-float-slow">
            <img
              src={imgSrc}
              alt="DukaanSathi AI Logo"
              onError={() => {
                if (imgSrc !== '/logo.svg') setImgSrc('/logo.svg');
              }}
              className="h-full w-full object-cover"
            />
          </div>
          <div className="absolute -bottom-2.5 -right-2.5 flex h-9 w-9 items-center justify-center rounded-2xl bg-[#F59E0B] text-[#17211B] shadow-lg ring-2 ring-[#166534]">
            <Mic className="w-4 h-4 stroke-[2.5]" />
          </div>
        </div>

        {/* Brand Wordmark */}
        <div className="flex items-center justify-center gap-2 animate-fade-up">
          <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white">
            DukaanSathi
          </h1>
          <span className="inline-flex items-center gap-1 rounded-xl bg-[#F59E0B] px-2.5 py-0.5 text-sm sm:text-base font-black text-[#17211B] shadow-md">
            <Sparkles className="w-3.5 h-3.5" />
            AI
          </span>
        </div>

        {/* Tagline */}
        <p
          className="mt-3 text-base sm:text-lg font-bold text-amber-100/95 tracking-tight animate-fade-up"
          style={{ animationDelay: '120ms' }}
        >
          &ldquo;Bolkar hisaab, bina rukawat dukaan.&rdquo;
        </p>

        {/* Feature Pill */}
        <p
          className="mt-2 inline-flex items-center gap-2 rounded-full bg-white/10 border border-white/15 px-3.5 py-1 text-[11px] sm:text-xs font-semibold text-emerald-100 animate-fade-up"
          style={{ animationDelay: '220ms' }}
        >
          <span>Voice Khata</span>
          <span className="text-[#F59E0B]">•</span>
          <span>Smart Inventory</span>
          <span className="text-[#F59E0B]">•</span>
          <span>WhatsApp Receipts</span>
        </p>

        {/* Live Voice Equalizer Wave */}
        <div
          aria-hidden="true"
          className="mt-7 flex items-end justify-center gap-1.5 h-7"
        >
          {[0, 120, 240, 160, 60].map((delay, i) => (
            <span
              key={i}
              className={`w-1.5 rounded-full animate-voice-wave ${
                i === 2 ? 'h-7 bg-[#F59E0B]' : i === 1 || i === 3 ? 'h-5 bg-amber-300/90' : 'h-3.5 bg-emerald-200/80'
              }`}
              style={{ animationDelay: `${delay}ms` }}
            />
          ))}
        </div>

        {/* Smooth Progress Bar */}
        <div className="mt-5 w-48 sm:w-56 h-1.5 rounded-full bg-white/15 overflow-hidden">
          <div className="h-full w-full rounded-full bg-gradient-to-r from-[#F59E0B] via-amber-300 to-emerald-300 animate-splash-progress" />
        </div>
      </div>

      {/* Subtle Footer */}
      <p className="absolute bottom-5 text-[11px] font-medium text-emerald-100/70 tracking-wide">
        Voice-First AI Business Copilot for Indian Shopkeepers
      </p>
    </div>
  );
};
