import {
  AbsoluteFill,
  Audio,
  staticFile,
  useCurrentFrame,
  delayRender,
  continueRender,
} from "remotion";
import { TransitionSeries } from "@remotion/transitions";
import { Race } from "./scenes/Race";
import { Pair } from "./scenes/Pair";
import { Desk, box, Logo, mint, ink, coral, cream, tween } from "./scenes/Desk";
for (const [name, file] of [
  ["Big", "jersey25"],
  ["Pixel", "jersey10"],
]) {
  const handle = delayRender("Font " + name);
  const font = new FontFace(name, "url(" + staticFile(file + ".ttf") + ")");
  font.load().then(() => {
    document.fonts.add(font);
    continueRender(handle);
  });
}
function Track({ intro = false }: { intro?: boolean }) {
  const t = useCurrentFrame();
  return (
    <AbsoluteFill>
      <Race />
      <div
        style={{
          ...box(0, 45, 1280, 165),
          fontFamily: "Big",
          fontSize: 140,
          textShadow: "0 10px " + ink,
          transform: "scale(" + (1 + 0.35 * (1 - tween(t % 45, 0, 8))) + ")",
        }}
      >
        {intro ? (t < 45 ? "YOUR GAMES." : "ON YOUR TV.") : "PLAY."}
      </div>
    </AbsoluteFill>
  );
}
function Shelf() {
  const t = useCurrentFrame(),
    zoom = tween(t, 47, 61);
  return (
    <>
      <div
        style={{ ...box(0, 50, 1280, 100), fontFamily: "Big", fontSize: 82 }}
      >
        On your TV menu
      </div>
      {[-1, 1, 0].map((i) => (
        <div
          key={i}
          style={{
            ...box(
              465 + i * 395,
              185 + (i ? 60 : -500 * (1 - tween(t, 0, 14))),
              350,
              370,
            ),
            background: i === 0 ? "#ffc44f" : i === 1 ? coral : mint,
            boxShadow: "0 14px #141328",
            transform: "scale(" + (i ? 0.75 : 1 + zoom * 5) + ")",
            opacity: i ? 0.65 : 1,
          }}
        >
          <div style={{ ...box(35, 20, 280, 14), background: "#0004" }} />
          <div
            style={{
              ...box(23, 52, 304, 272),
              background: ink,
              overflow: "hidden",
            }}
          >
            {i ? (
              <div
                style={{
                  fontSize: 148,
                  paddingTop: 40,
                  color: i === 1 ? coral : mint,
                }}
              >
                {i === 1 ? "✦" : "◉"}
              </div>
            ) : (
              <Race small />
            )}
            <div
              style={{
                ...box(0, 15, 304, 66),
                fontFamily: "Big",
                fontSize: 55,
                textShadow: "0 5px " + ink,
              }}
            >
              {i === 1 ? "ORBIT" : i ? "LUNA" : "TURBO DUSK"}
            </div>
          </div>
        </div>
      ))}
      <div
        style={{
          ...box(0, 599, 1280, 80),
          fontSize: 57,
          color: mint,
          opacity: 1 - zoom,
        }}
      >
        ▶ &nbsp; Play
      </div>
    </>
  );
}
function End() {
  const t = useCurrentFrame();
  return (
    <div
      style={{
        ...box(0, 104, 1280, 550),
        transform: "scale(" + (1 + 0.24 * (1 - tween(t, 0, 10))) + ")",
      }}
    >
      <Logo size={234} />
      <div style={{ fontFamily: "Big", fontSize: 126, lineHeight: 1.2 }}>
        Open Game Console
      </div>
      <div style={{ color: mint, fontSize: 78, marginTop: 20 }}>
        {["Drag.", "Drop.", "Play."].map((w, i) => (
          <span key={w} style={{ opacity: tween(t, 5 + i * 9, 10 + i * 9) }}>
            {" "}
            {w}{" "}
          </span>
        ))}
      </div>
    </div>
  );
}
export function Video() {
  const t = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: ink }}>
      <Audio src={staticFile("drive.wav")} />
      <div
        style={{
          ...box(0, 0, 1280, 720),
          transform: "scale(1.5)",
          transformOrigin: "top left",
          overflow: "hidden",
          background: "radial-gradient(ellipse at center,#13515b,#11152a)",
          color: cream,
          fontFamily: "Pixel",
          textAlign: "center",
        }}
      >
        {Array.from({ length: 60 }, (_, i) => (
          <div
            key={i}
            style={{
              ...box(
                (i * 197) % 1280,
                (i * i * 43 + 720 - t * 0.47) % 720,
                (i % 4) + 3,
                (i % 4) + 3,
              ),
              background: i % 2 ? mint : coral,
              opacity: 0.25,
            }}
          />
        ))}
        <TransitionSeries>
          {[
            <Track intro />,
            <Pair />,
            <Desk />,
            <Shelf />,
            <Track />,
            <End />,
          ].map((child, i) => (
            <TransitionSeries.Sequence
              key={i}
              durationInFrames={[90, 90, 240, 60, 60, 90][i]}
            >
              {child}
            </TransitionSeries.Sequence>
          ))}
        </TransitionSeries>
        <AbsoluteFill
          style={{
            background:
              "repeating-linear-gradient(transparent 0px 3px,#0a00100c 3px 4px)",
          }}
        />
        {[90, 180, 300, 420, 480, 540].map((n) => (
          <AbsoluteFill
            key={n}
            style={{
              background: cream,
              opacity: Math.max(0, 0.5 - Math.abs(t - n) * 0.14),
            }}
          />
        ))}
      </div>
    </AbsoluteFill>
  );
}
