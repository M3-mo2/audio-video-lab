import { Composition, staticFile } from "remotion";
import React from "react";
import { AudioRing } from "./AudioRing";

/**
 * Remotion path: every frame is a pure function of the frame number, so the same
 * composition renders identically in the Studio, in CI and on a server.
 * Audio is analysed once with getAudioData (see AudioRing) and cached.
 */
export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="AudioRing"
        component={AudioRing}
        durationInFrames={720}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={{ audio: staticFile("track.wav"), title: "AUDIO RING" }}
      />
      <Composition
        id="AudioRingVertical"
        component={AudioRing}
        durationInFrames={720}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{ audio: staticFile("track.wav"), title: "AUDIO RING" }}
      />
    </>
  );
};
