import { Composition } from "remotion";
import { Video } from "./Composition";
export const RemotionRoot = () => (
  <Composition
    id="DropAndPlay"
    component={Video}
    width={1920}
    height={1080}
    fps={30}
    durationInFrames={630}
  />
);
