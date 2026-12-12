import { useCurrentFrame } from "remotion";
import { box, coral, mint, ink, tween } from "./Desk";
export function Pair() {
  const t = useCurrentFrame();
  return (
    <>
      <div
        style={{ ...box(0, 79, 1280, 140), fontFamily: "Big", fontSize: 112 }}
      >
        Pair once<span style={{ color: coral }}>.</span>
      </div>
      <div style={{ ...box(0, 207, 1280, 70), color: mint, fontSize: 50 }}>
        Use the TV code on a computer on the same network.
      </div>
      {["4", "8", "2", "9", "1", "3"].map((n, i) => (
        <div
          key={n}
          style={{
            ...box(
              186 + i * 149 + (i > 2 ? 30 : 0),
              320 + 60 * (1 - tween(t, 5 + i * 3, 16 + i * 3)),
              130,
              155,
            ),
            fontFamily: "Big",
            fontSize: 130,
            lineHeight: "155px",
            color: ink,
            background: t >= 36 + i * 5 ? mint : "#fff2d8",
            opacity: tween(t, 5 + i * 3, 16 + i * 3),
            boxShadow: "0 10px " + (t >= 36 + i * 5 ? "#298d86" : coral),
          }}
        >
          {n}
        </div>
      ))}
      <div style={{ ...box(0, 553, 1280, 78), fontSize: 53 }}>
        TV menu <span style={{ color: coral }}>›</span> Send from a computer
      </div>
    </>
  );
}
