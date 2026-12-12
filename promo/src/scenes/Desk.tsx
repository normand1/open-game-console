import {
  Img,
  staticFile,
  useCurrentFrame,
  interpolate,
  Easing,
} from "remotion";
export const coral = "#ff8272",
  cream = "#fff2d8",
  mint = "#82f9dd",
  ink = "#191929";
export const tween = (t: number, a: number, b: number) =>
  interpolate(t, [a, b], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.35, 0, 0.16, 1),
  });
export const box = (
  left: number,
  top: number,
  width: number,
  height: number,
): React.CSSProperties => ({ position: "absolute", left, top, width, height });
export const Logo = ({ size }: { size: number }) => (
  <Img
    src={staticFile("icon.png")}
    style={{ width: size, height: size, imageRendering: "pixelated" }}
  />
);
export function Desk() {
  const t = useCurrentFrame(),
    drag = tween(t, 48, 118),
    grab = tween(t, 9, 43),
    done = t >= 120,
    ready = t >= 180,
    progress = tween(t, 122, 180);
  const x = 160 + 140 * grab + 582 * drag,
    y = 590 - 133 * grab - 90 * Math.sin(drag * Math.PI);
  return (
    <>
      <div
        style={{
          ...box(0, 56, 1280, 120),
          fontSize: 88,
          fontFamily: "Big",
          color: cream,
        }}
      >
        {ready
          ? "Installed on your console"
          : done
            ? "Installing on your console"
            : t < 72
              ? "Drag from your computer"
              : "Drop on the console page"}
      </div>
      <div
        style={{
          ...box(85, 209, 422, 354),
          background: cream,
          color: ink,
          boxShadow: "12px 14px #101122",
        }}
      >
        <div
          style={{
            background: coral,
            fontSize: 44,
            lineHeight: "70px",
            fontFamily: "Big",
          }}
        >
          Downloads
        </div>
        {["setup_orbit.sh", "Turbo Dusk.sfc"].map((n, i) => (
          <div
            key={n}
            style={{
              margin: "25px 18px",
              background: t >= 42 && !done ? "#98e6d5" : "#e6dbca",
              fontSize: 40,
              lineHeight: "100px",
              textAlign: "left",
              paddingLeft: 20,
            }}
          >
            <span
              style={{
                background: ink,
                color: cream,
                fontSize: 28,
                padding: 7,
                marginRight: 15,
              }}
            >
              {i ? "ROM" : "GOG"}
            </span>
            {n}
          </div>
        ))}
      </div>
      <div
        style={{
          ...box(633, 209, 560, 354),
          background: "#116064",
          boxShadow: "12px 14px #101122",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            paddingLeft: 24,
            background: "#222326",
            fontFamily: "Big",
            fontSize: 44,
            height: 70,
            borderBottom: "6px solid " + coral,
          }}
        >
          <Logo size={61} />
          Send games
        </div>
        <div
          style={{
            margin: 22,
            border: "4px dashed " + (drag > 0.6 ? mint : cream),
            height: 220,
            background: drag > 0.6 ? "#0c4a51" : "transparent",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            flexDirection: "column",
          }}
        >
          <div
            style={{
              fontSize: 66,
              fontFamily: "Big",
              color: ready ? mint : cream,
            }}
          >
            {ready
              ? "Ready to play"
              : done
                ? "Installing…"
                : drag > 0.6
                  ? "Let go to send"
                  : "Drop games here"}
          </div>
          {done ? (
            <div
              style={{ width: 370, height: 25, background: ink, marginTop: 15 }}
            >
              <div
                style={{ width: progress * 370, height: 25, background: mint }}
              />
            </div>
          ) : (
            <div style={{ fontSize: 38, color: mint }}>
              ROMs, GOG installers
            </div>
          )}
        </div>
      </div>
      <div style={{ ...box(0, 606, 1280, 65), fontSize: 45, color: mint }}>
        Supported GOG installers and ROMs
      </div>
      {t >= 43 && !done && (
        <div
          style={{
            ...box(x - 220, y + 10, 213, 65),
            background: coral,
            color: ink,
            fontSize: 46,
            lineHeight: "65px",
            boxShadow: "6px 7px " + ink,
            transform: "rotate(-5deg)",
          }}
        >
          2 files
        </div>
      )}
      <svg
        style={{
          ...box(
            x + 110 * tween(t, 121, 142),
            y + 26 * tween(t, 121, 142),
            68,
            82,
          ),
          opacity: 1 - tween(t, 128, 143),
          transform:
            "scale(" + (1 - 0.25 * Math.exp(-(((t - 43) / 4) ** 2))) + ")",
        }}
        viewBox="0 0 68 82"
      >
        <path
          stroke="#111321"
          strokeWidth="5"
          fill="white"
          d="M4 4L58 44L36 46L49 71L35 78L21 52L4 68Z"
        />
      </svg>
    </>
  );
}
