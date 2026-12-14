import React from 'react';
import {AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';

export const Intro: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const scale = spring({frame, fps, config: {damping: 12}});
  const opacity = interpolate(frame, [20, 40], [0, 1], {extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{backgroundColor: '#0b0b10', justifyContent: 'center', alignItems: 'center'}}>
      <Img src={staticFile('logo.webp')} style={{width: 420, transform: `scale(${scale})`}} />
      <div style={{color: 'white', fontSize: 90, fontFamily: 'sans-serif', fontWeight: 700, marginTop: 60, opacity}}>
        C-Insight
      </div>
    </AbsoluteFill>
  );
};
