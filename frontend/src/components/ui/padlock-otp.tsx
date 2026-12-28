"use client";

import {
  animate,
  motion,
  useMotionValue,
  useReducedMotion,
  useTransform,
  type Transition,
} from "motion/react";
import * as React from "react";
import s from "./padlock.module.css";

/**
 * closing: the shackle swings in and drops. idle: locked, waiting for a code.
 * checking: waiting for the answer. set: the digits catch, one by one. Then open or wrong.
 */
type Phase = "closing" | "idle" | "checking" | "set" | "open" | "wrong";

const defaultCopy = {
  title: "Enter your code",
  description: "We sent 6 digits to your phone.",
  openTitle: "Unlocked",
  openDescription: "Welcome back.",
  expires: "Expires in",
  expired: "This code has expired",
  checking: "Checking",
  wrong: "Code not accepted",
  accepted: "Code accepted",
  resend: "Resend code",
};

export interface PadlockOtpProps {
  /** The digits typed so far. */
  value: string;
  onValueChange: (value: string) => void;
  /** Return true, or a promise of true, when the code is correct. */
  onVerify: (code: string) => boolean | Promise<boolean>;
  /** Called when the lock has opened. */
  onOpen?: () => void;
  /** Called when the person asks for a new code. */
  onResend?: () => void;
  /** Number of digits. */
  length?: number;
  /** Seconds until the code expires. */
  expiresIn?: number;
  resendIn?: number;
  /** Color of the shackle. Any CSS color. */
  metal?: string;
  /** Replace any of the words on the card. */
  copy?: Partial<typeof defaultCopy>;
  disabled?: boolean;
  className?: string;
}

/** Every shade of the metal is worked out from the one color it is given. */
const tone = (color: string, light: number, chroma = 1, hue = 0, alpha = 1) =>
  `oklch(from ${color} ${light} calc(c * ${chroma}) calc(h + ${hue}) / ${alpha})`;

/** Lightness, chroma and hue across a round bar, from its edge to the shine. */
const BAR = [
  [0.46, 0.7, -6],
  [0.36, 0.75, -8],
  [0.45, 0.9, -6],
  [0.57, 0.95, -3],
  [0.67, 0.9, 0],
  [0.75, 0.8, 2],
  [0.83, 0.6, 4],
  [0.95, 0.25, 6],
];
const SHACKLE = "M19 144V88a72 72 0 0 1 144 0V222";

function Shackle({
  metal,
  ...grip
}: { metal: string } & React.SVGProps<SVGPathElement>) {
  const id = React.useId();
  return (
    <svg viewBox="0 0 182 222" fill="none" className={s.bar}>
      <defs>
        <mask
          id={`${id}-bar`}
          maskUnits="userSpaceOnUse"
          x="0"
          y="0"
          width="182"
          height="222"
        >
          <path d={SHACKLE} stroke="white" strokeWidth="26" />
        </mask>
        {/* Light from above, and shade where the bar meets the card */}
        <linearGradient
          id={`${id}-light`}
          gradientUnits="userSpaceOnUse"
          x1="0"
          y1="3"
          x2="0"
          y2="126"
        >
          <stop
            offset="0"
            style={{ stopColor: tone(metal, 0.98, 0.2, 6, 0.3) }}
          />
          <stop
            offset="0.35"
            style={{ stopColor: tone(metal, 0.98, 0.2, 6, 0) }}
          />
          <stop
            offset="0.7"
            style={{ stopColor: tone(metal, 0.2, 0.4, -8, 0) }}
          />
          <stop
            offset="1"
            style={{ stopColor: tone(metal, 0.2, 0.4, -8, 0.6) }}
          />
        </linearGradient>
      </defs>
      <g mask={`url(#${id}-bar)`}>
        {BAR.map(([l, c, h], i) => {
          const u = i / (BAR.length - 1);
          return (
            <path
              key={i}
              d={SHACKLE}
              strokeWidth={27 * (1 - u) + 1.6}
              transform={`translate(${-u * 4.6} ${-u * 4})`}
              className={i > 1 ? s.blur : undefined}
              style={{ stroke: tone(metal, l, c, h) }}
            />
          );
        })}
        <path d={SHACKLE} strokeWidth="27" stroke={`url(#${id}-light)`} />
      </g>
      {/* The notch that the latch holds, and the cut end of the bar */}
      <path
        d="M32 124h-5.5a4 4 0 0 0 0 9H32z"
        style={{ fill: tone(metal, 0.2, 0.4, -10) }}
      />
      <ellipse
        cx="19"
        cy="144"
        rx="13"
        ry="2.4"
        style={{ fill: tone(metal, 0.4, 0.8, -8) }}
      />
      {/* A wider, unseen path that is easy to grab */}
      <path d={SHACKLE} strokeWidth="44" stroke="transparent" {...grip} />
    </svg>
  );
}

const FACES = [-2, -1, 0, 1, 2];

/** One number wheel. A new digit turns into place and the next ones stay in sight. */
function Wheel({ digit }: { digit: number }) {
  const reduced = useReducedMotion() ?? false;
  const faces = React.useRef<(HTMLSpanElement | null)[]>([]);
  React.useLayoutEffect(() => {
    const paint = (p: number) =>
      FACES.forEach((offset, n) => {
        const el = faces.current[n];
        if (!el) return;
        const k = Math.round(p) + offset;
        const angle = (k - p) * 0.9;
        el.textContent = String(((k % 10) + 10) % 10);
        el.style.transform = `translateY(${Math.sin(angle) * 32}px) scaleY(${Math.max(0, Math.cos(angle))})`;
        el.style.opacity = String(
          Math.abs(angle) > 1.5 ? 0 : 1 - 0.7 * Math.min(1, Math.abs(k - p)),
        );
      });
    paint(reduced ? digit : digit - 2);
    if (reduced) return;
    const turn = animate(digit - 2, digit, {
      duration: 0.2,
      ease: [0.2, 0.7, 0.2, 1],
      onUpdate: paint,
    });
    return () => turn.stop();
  }, [digit, reduced]);
  return FACES.map((offset, n) => (
    <span
      key={offset}
      ref={(el) => {
        faces.current[n] = el;
      }}
      className={s.digit}
    />
  ));
}

const clock = (s: number) =>
  `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
const CATCH = 60;
/** The further you pull, the harder it gets. */
const resist = (distance: number, limit: number) =>
  Math.sign(distance) * limit * (1 - 1 / (Math.abs(distance) / limit + 1));

/**
 * A one-time code card that is a padlock. It snaps shut when it appears and stays
 * shut until the code is right. Pull the shackle and it holds. So does a wrong code.
 */
export function PadlockOtp({
  value,
  onValueChange,
  onVerify,
  onOpen,
  onResend,
  length = 6,
  expiresIn = 600,
  resendIn = 60,
  metal = "var(--action)",
  copy,
  disabled = false,
  className = "",
}: PadlockOtpProps) {
  const text = { ...defaultCopy, ...copy };
  const reduced = useReducedMotion() ?? false;
  const id = React.useId();
  const inputRef = React.useRef<HTMLInputElement>(null);
  const [phase, setPhase] = React.useState<Phase>("closing");
  const [focused, setFocused] = React.useState(false);
  const [left, setLeft] = React.useState(expiresIn);
  const [cooldown, setCooldown] = React.useState(resendIn);
  const callbacks = React.useRef({ onVerify, onOpen, onValueChange });
  React.useEffect(() => {
    callbacks.current = { onVerify, onOpen, onValueChange };
  });

  React.useEffect(() => {
    const start = Date.now();
    inputRef.current?.focus({ preventScroll: true });
    const tick = setInterval(() => {
      const elapsed = Math.floor((Date.now() - start) / 1000);
      setLeft(Math.max(0, expiresIn - elapsed));
      setCooldown(Math.max(0, resendIn - elapsed));
      if (elapsed >= Math.max(resendIn, expiresIn)) clearInterval(tick);
    }, 1000);
    return () => clearInterval(tick);
  }, [expiresIn, resendIn]);

  const full = value.length === length;
  React.useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    const wait = (ms: number) =>
      new Promise<void>((done) => {
        timer = setTimeout(done, reduced ? ms / 4 : ms);
      });
    const run = async () => {
      if (!full) {
        // The first time, let the shackle swing in and drop.
        await wait(400);
        if (live) setPhase("idle");
        return;
      }
      const answer = Promise.resolve()
        .then(() => callbacks.current.onVerify(value))
        .catch(() => false);
      await wait(180);
      if (!live) return;
      setPhase("checking");
      const [ok] = await Promise.all([answer, wait(520)]);
      if (!live) return;
      if (ok) {
        setPhase("set");
        await wait(length * CATCH + 140);
        if (!live) return;
        setPhase("open");
        callbacks.current.onOpen?.();
      } else {
        setPhase("wrong");
        await wait(1200);
        if (!live) return;
        callbacks.current.onValueChange("");
        setPhase("idle");
        inputRef.current?.focus();
      }
    };
    queueMicrotask(() => {
      if (live) void run();
    });
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [full, value, length, reduced]);

  // Pulling the shackle: it has a little play, then the whole lock comes along.
  const pullX = useMotionValue(0);
  const pullY = useMotionValue(0);
  const play = useTransform(pullY, [-8, 0], [-4, 0]);
  const tilt = useTransform(pullX, (x) => x * 0.14);
  const from = React.useRef<{ x: number; y: number } | null>(null);
  const letGo = () => {
    if (!from.current) return;
    from.current = null;
    const back: Transition = reduced
      ? { duration: 0 }
      : { type: "spring", stiffness: 900, damping: 26 };
    animate(pullX, 0, { ...back, velocity: 0 });
    animate(pullY, 0, { ...back, velocity: 0 });
  };

  const open = phase === "open";
  const wrong = phase === "wrong";
  const caught = phase === "set" || open;
  const busy = phase === "checking" || phase === "set";
  const expired = left === 0 && !full;
  const still: Transition = { duration: 0 };

  return (
    <div data-phase={phase} className={s.padlock + " " + className}>
      <motion.div style={{ x: pullX, y: pullY, rotate: tilt, originY: 0 }}>
        <motion.div
          initial={false}
          animate={{
            x: wrong && !reduced ? [0, -5, 5, -4, 3, 0] : 0,
            y: phase === "idle" && !reduced ? [0, 2.5, 0] : 0,
          }}
          transition={{ x: { duration: 0.4 }, y: { duration: 0.16 } }}
          className={s.base}
        >
          <motion.div
            aria-hidden="true"
            className={s.shackle}
            style={{ originX: 0.896, originY: 0.6, transformPerspective: 700 }}
            initial={reduced ? false : { y: 0, rotateY: -38 }}
            animate={{
              y: open ? 0 : wrong && !reduced ? [26, 21, 26, 21, 26] : 26,
              rotateY: open ? -38 : 0,
            }}
            transition={
              reduced
                ? still
                : open
                  ? {
                      y: { duration: 0.12, ease: "easeOut" },
                      rotateY: {
                        type: "spring",
                        duration: 0.5,
                        bounce: 0.1,
                        delay: 0.1,
                      },
                    }
                  : phase === "closing"
                    ? {
                        rotateY: {
                          duration: 0.18,
                          delay: 0.1,
                          ease: [0.4, 0, 0.6, 1],
                        },
                        y: { duration: 0.1, delay: 0.3, ease: "easeIn" },
                      }
                    : { duration: 0.4 }
            }
          >
            <motion.div className={s.touch} style={{ y: play }}>
              <Shackle
                metal={metal}
                className={open ? "" : s.grip}
                onMouseDown={(e) => e.preventDefault()} // keeps the focus in the code field
                onPointerDown={(e) => {
                  if (open || e.button) return;
                  e.preventDefault();
                  e.currentTarget.setPointerCapture(e.pointerId);
                  pullX.stop();
                  pullY.stop();
                  from.current = { x: e.clientX, y: e.clientY };
                }}
                onPointerMove={(e) => {
                  if (!from.current) return;
                  pullX.set(resist(e.clientX - from.current.x, 40));
                  pullY.set(resist(e.clientY - from.current.y, 46));
                }}
                onPointerUp={letGo}
                onPointerCancel={letGo}
              />
            </motion.div>
          </motion.div>

          <div className={s.card}>
            {/* Collars around the two holes */}
            {["left", "right"].map((side) => (
              <span
                key={side}
                aria-hidden="true"
                className={s.collar}
                data-side={side}
                style={{
                  background: `linear-gradient(90deg, ${tone(metal, 0.36, 0.75, -8)}, ${tone(metal, 0.78, 0.7, 3)} 28%, ${tone(metal, 0.52, 0.95, -4)} 70%, ${tone(metal, 0.36, 0.75, -8)})`,
                }}
              />
            ))}

            <h2 className={s.title}>{open ? text.openTitle : text.title}</h2>
            <p id={`${id}-hint`} className={s.hint}>
              {open ? text.openDescription : text.description}
            </p>

            <div className={s.slots}>
              {Array.from({ length }, (_, i) => {
                const digit = value[i];
                const active = focused && !full && i === value.length;
                return (
                  <div
                    key={i}
                    aria-hidden="true"
                    className={s.slot}
                    data-active={active}
                    data-wrong={wrong}
                    style={
                      caught
                        ? {
                            borderColor: metal,
                            transitionDelay: reduced
                              ? undefined
                              : `${i * CATCH}ms`,
                          }
                        : undefined
                    }
                  >
                    {digit && <Wheel key={digit} digit={Number(digit)} />}
                    <span className={s.shade} />
                    {active && (
                      <motion.span
                        className={s.caret}
                        animate={
                          reduced ? undefined : { opacity: [1, 1, 0, 0] }
                        }
                        transition={{
                          duration: 1.06,
                          times: [0, 0.5, 0.5, 1],
                          repeat: Infinity,
                          ease: "linear",
                        }}
                      />
                    )}
                  </div>
                );
              })}
              <input
                ref={inputRef}
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                aria-label={text.title}
                aria-describedby={`${id}-hint`}
                aria-invalid={wrong}
                disabled={disabled || expired}
                readOnly={full}
                value={value}
                onChange={(e) =>
                  onValueChange(
                    e.target.value.replace(/\D/g, "").slice(0, length),
                  )
                }
                onFocus={() => setFocused(true)}
                onBlur={() => setFocused(false)}
                className={s.entry}
              />
            </div>

            <div className={s.feedback}>
              <span className={s.message} data-wrong={wrong}>
                {busy && (
                  <svg
                    viewBox="0 0 16 16"
                    className={s.spin}
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    aria-hidden="true"
                  >
                    <circle cx="8" cy="8" r="6.5" opacity="0.25" />
                    <path
                      d="M14.5 8A6.5 6.5 0 0 0 8 1.5"
                      strokeLinecap="round"
                    />
                  </svg>
                )}
                {open && (
                  <svg
                    viewBox="0 0 16 16"
                    className={s.icon}
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M3 8.5l3.3 3.3L13 5" />
                  </svg>
                )}
                {open
                  ? text.accepted
                  : wrong
                    ? text.wrong
                    : busy
                      ? text.checking
                      : expired
                        ? text.expired
                        : `${text.expires} ${clock(left)}`}
              </span>
              {!open && (
                <button
                  type="button"
                  disabled={disabled || full || cooldown > 0}
                  onClick={() => {
                    onValueChange("");
                    onResend?.();
                    inputRef.current?.focus();
                  }}
                  className={s.resend}
                >
                  {cooldown > 0 ? "Resend in " + clock(cooldown) : text.resend}
                </button>
              )}
            </div>
          </div>
        </motion.div>
      </motion.div>
      <span role="status" className={s.sr}>
        {open ? text.openTitle : wrong ? text.wrong : busy ? text.checking : ""}
      </span>
    </div>
  );
}

export default PadlockOtp;
