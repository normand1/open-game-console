import { useCurrentFrame } from "remotion";
export function Race({ small = false }: { small?: boolean }) {
  const t = useCurrentFrame(),
    x = Math.round(160 + 23 * Math.sin(t / 15)),
    y = 145 + Math.round(Math.sin(t * 0.8) * 0.6);
  return (
    <svg
      width="100%"
      height="100%"
      viewBox="0 0 320 180"
      preserveAspectRatio="xMidYMid slice"
      shapeRendering="crispEdges"
    >
      <defs>
        <linearGradient id="sky" x2="0" y2="1">
          <stop stopColor="#151436" />
          <stop offset=".5" stopColor="#793877" />
          <stop offset="1" stopColor="#ff8668" />
        </linearGradient>
      </defs>
      <path fill="url(#sky)" d="M0 0H320V104H0Z" />
      {Array.from({ length: 85 }, (_, i) => (
        <rect
          key={i}
          x={(i * 71) % 320}
          y={(i * i * 31) % 85}
          width={i % 8 ? 1 : 2}
          height="1"
          fill="#fff2bd"
          opacity={0.55 + 0.4 * Math.sin(t / 6 + i)}
        />
      ))}
      <circle cx="160" cy="84" r="34" fill="#ffee99" />
      {[71, 77, 84, 92].map((h, i) => (
        <rect key={h} x="125" y={h} width="70" height={i + 1} fill="#f77a68" />
      ))}
      {["#823d70", "#392857", "#142039"].map((c, j) => (
        <polygon
          key={c}
          fill={c}
          points={
            "0,106 " +
            Array.from(
              { length: 81 },
              (_, i) =>
                i * 4 +
                "," +
                Math.round(
                  100 -
                    (Math.abs(i - 40) * 0.8 + 5) *
                      (1.1 +
                        0.43 * Math.sin(i * 0.51 + j) +
                        0.13 * Math.cos(i * 6.6 + j)) *
                      (1 - j * 0.29),
                ),
            ).join(" ") +
            " 320,106"
          }
        />
      ))}
      <path fill="#16757a" d="M0 103H320V180H0Z" />
      <path fill="#242035" d="M153 103H167L320 180H0Z" />
      {Array.from({ length: 20 }, (_, i) => {
        const z = Math.pow(2, ((i + t * 0.14) % 20) / 3 - 6.66),
          h = 103 + 78 * z,
          w = 7 + 154 * z;
        return (
          <g key={i}>
            {[-1, 1].map((s) => (
              <g key={s} transform={`translate(160 ${h}) scale(${s} 1)`}>
                <path
                  fill={i % 2 ? "#ff796e" : "#fff4c9"}
                  d={`M${w} 0l${36 * z} ${18 * z}h${12 * z}l${-38 * z} ${-18 * z}Z`}
                />
                {i % 2 === 0 && (
                  <path
                    fill="#fde4a6"
                    d={`M${w * 0.33} 0l${10 * z} ${16 * z}h${6 * z}l${-12 * z} ${-16 * z}Z`}
                  />
                )}
                {i % 3 === 0 && (
                  <g transform={`translate(${w * 1.45} 0) scale(${z})`}>
                    <path fill="#15152c" d="M-5 0V-65H6V0Z" />
                    <path fill="#76fff0" d="M-4 -62H5V-21H-4Z" />
                  </g>
                )}
              </g>
            ))}
          </g>
        );
      })}
      {!small && (
        <g transform={`translate(${x} ${y})`}>
          <ellipse rx="42" ry="6" cy="12" fill="#120e25" />
          <path fill="#101527" d="M-35 -10H35V14H22V10H-22V14H-35Z" />
          <path fill="#ff685e" d="M-37 4V-10H-28L-20 -23H20L28 -10H37V4Z" />
          <path fill="#172239" d="M-24 -11L-18 -21H18L24 -11Z" />
          <path fill="#4bb8bd" d="M-21 -13L-17 -20H17L18 -18H-7L-12 -13Z" />
          <path fill="#a12854" d="M-36 -7H36V3H-36Z" />
          <path stroke="#ffe99f" strokeWidth="4" d="M-32 -3H-13M13 -3H32" />
          <path stroke="#ffb280" strokeWidth="3" d="M-36 -10H36" />
          <path fill="#fff4da" d="M-7 0H7V6H-7Z" />
          {[-23, 23].map((i) => (
            <path
              key={i}
              fill="#73fffb"
              d={`M${i - 4} 8h8l-4 ${7 + (t % 5)}Z`}
            />
          ))}
        </g>
      )}
    </svg>
  );
}
