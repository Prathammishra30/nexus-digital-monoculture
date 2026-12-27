import {
  Box,
  GitBranch,
  Database,
  Server,
  Layers,
  CodeXml,
} from "lucide-react";

// A deterministic triangulated landscape. The coordinates are decorative,
// independent of register data and identical on the server and client.
function mesh() {
  const rows: number[][][] = [];
  let seed = 75;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const lines: string[] = [],
    dots: string[] = [],
    stars: string[] = [];
  for (let j = 0; j < 12; j++) {
    const row: number[][] = [];
    for (let i = 0; i < 53; i++) {
      const x = Math.round(-56 + i * 30 + rand() * 26);
      const y = Math.round(
        160 +
          j * 14 +
          53 * Math.cos((x - 705) / 216 + j * 0.16) +
          37 * Math.sin(x / 87 + j * 0.41) +
          rand() * 23,
      );
      for (const to of [row[i - 1], rows[j - 1]?.[i], rows[j - 1]?.[i + 1]]) {
        if (to) lines.push("M" + x + " " + y + "L" + to.join(" "));
      }
      row.push([x, y]);
      const bright = rand() > 0.92;
      (bright ? stars : dots).push("M" + x + " " + y + "h.01");
    }
    rows.push(row);
  }
  return { lines: lines.join(""), dots: dots.join(""), stars: stars.join("") };
}
const terrain = mesh();
export function Horizon({ className }: { className?: string }) {
  return (
    <svg
      className={className}
      aria-hidden="true"
      viewBox="0 0 1440 400"
      fill="none"
      preserveAspectRatio="none"
    >
      <defs>
        <radialGradient id="halo">
          <stop stopColor="white" stopOpacity=".85" />
          <stop offset="1" stopColor="#bcefff" stopOpacity="0" />
        </radialGradient>
        <linearGradient id="glass" x2="0" y2="1">
          <stop stopColor="white" stopOpacity=".6" />
          <stop offset="1" stopColor="#b1daff" stopOpacity=".16" />
        </linearGradient>
      </defs>
      <g stroke="white" strokeLinecap="round">
        <path d={terrain.lines} opacity=".26" strokeWidth=".8" />
        <path d={terrain.dots} strokeWidth="3" opacity=".7" />
        <path d={terrain.stars} strokeWidth="6" />
        <path
          d="M-10 155 Q85 44 186 90 T390 183 Q494 236 630 236 T1030 162 Q1130 130 1240 72 T1460 124"
          opacity=".66"
          strokeDasharray="4 7"
        />
        <path
          d="M186 90 L125 172 273 140 Z M1240 72 L1150 171 1340 151 Z M390 183 273 140 M1030 162 1150 171"
          opacity=".55"
        />
      </g>
      {(
        [
          [186, 90, Box],
          [390, 183, GitBranch],
          [1240, 72, Database],
          [1030, 162, Server],
          [62, 66, CodeXml],
          [1374, 85, Layers],
        ] as const
      ).map(([x, y, Icon], i) => (
        <g
          key={i}
          transform={`translate(${x} ${y}) scale(${i < 4 ? 1 : 0.62})`}
        >
          <circle r="54" fill="url(#halo)" opacity=".37" />
          <circle r="33" stroke="white" strokeOpacity=".32" />
          <circle
            r="25"
            stroke="white"
            strokeOpacity=".85"
            fill="url(#glass)"
          />
          <Icon
            x="-12"
            y="-12"
            color="white"
            strokeWidth="1.7"
            style={{ width: 24, height: 24 }}
          />
        </g>
      ))}
    </svg>
  );
}
export function Illustration({
  kind,
  className,
}: {
  kind: number;
  className: string;
}) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      viewBox="0 0 300 156"
      fill="none"
      stroke="currentColor"
    >
      {kind === 0 ? (
        <>
          {[41, 67, 96, 127].map((r) => (
            <circle key={r} cx="150" cy="82" r={r} opacity=".18" />
          ))}
          {[
            [56, 61],
            [97, 122],
            [209, 52],
            [244, 104],
            [133, 17],
          ].map(([x, y], i) => (
            <g key={x}>
              <path
                d={`M150 82L${x} ${y}`}
                strokeDasharray="3 4"
                opacity=".7"
              />
              <circle cx={x} cy={y} r={i % 2 ? 9 : 6} fill="var(--panel)" />
              <circle cx={x} cy={y} r="3" fill="currentColor" />
            </g>
          ))}
          <circle cx="150" cy="82" r="25" fill="var(--panel)" />
          <GitBranch x="138" y="70" style={{ width: 24, height: 24 }} />
        </>
      ) : kind === 1 ? (
        <>
          {Array.from({ length: 7 }, (_, i) => (
            <path
              key={i}
              d={`M0 ${15 + i * 21}H${42 + i * 5} Q${58 + i * 5} ${15 + i * 21} ${58 + i * 5} 78 H150 M300 ${15 + i * 21}H${258 - i * 5} Q${242 - i * 5} ${15 + i * 21} ${242 - i * 5} 78 H150`}
              opacity=".45"
            />
          ))}
          <rect
            x="93"
            y="47"
            width="114"
            height="62"
            rx="12"
            fill="var(--panel)"
          />
          {[13, 22, 31, 41, 28, 18, 10].map((h, i) => (
            <rect
              key={i}
              x={111 + i * 12}
              y={99 - h}
              width="7"
              height={h}
              rx="3.5"
              fill="currentColor"
              opacity={0.92 - Math.abs(i - 3) * 0.19}
            />
          ))}
        </>
      ) : (
        <>
          {Array.from({ length: 136 }, (_, i) => {
            const x = i % 17,
              y = Math.floor(i / 17),
              d = Math.abs(x - 8) + Math.abs(y - 3);
            return (
              <rect
                key={i}
                x={13 + x * 16.5}
                y={13 + y * 17}
                rx="2"
                width="10"
                height="10"
                stroke="none"
                fill={d <= 2 ? "#ef627d" : "currentColor"}
                opacity={d <= 2 ? 1 - d * 0.21 : (((i * 13) % 9) + 1) * 0.065}
              />
            );
          })}
        </>
      )}
    </svg>
  );
}
