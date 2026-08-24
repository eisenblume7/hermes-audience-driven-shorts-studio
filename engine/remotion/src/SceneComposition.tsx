import React from 'react';
import {AbsoluteFill, Sequence, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';

type Layer = {type: string; text?: string; description?: string; source_ids?: string[]};
type Scene = {scene: string; start: number; end: number; composition: Layer[]; camera?: {type: string; intensity: number}};
type Props = {timeline: Scene[]; duration: number; style: string};

const layerText = (layer: Layer) => layer.text || layer.description || layer.type.toUpperCase();

const SceneVisual: React.FC<{scene: Scene}> = ({scene}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const progress = interpolate(frame, [0, Math.max(1, (scene.end - scene.start) * fps)], [0, 1], {extrapolateRight: 'clamp'});
  const scale = 1 + (scene.camera?.type === 'push_in' ? (scene.camera.intensity || 0.05) * progress : 0);
  return (
    <AbsoluteFill style={{backgroundColor: '#0B1020', color: 'white', fontFamily: 'Arial', transform: `scale(${scale})`, padding: 72}}>
      <div style={{color: '#00D9FF', fontSize: 32}}>{scene.scene} / {scene.composition.find((l) => !['background', 'caption', 'source_citation'].includes(l.type))?.type?.toUpperCase()}</div>
      <div style={{flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', flexDirection: 'column', gap: 36}}>
        {scene.composition.filter((layer) => !['background', 'caption'].includes(layer.type)).map((layer, index) => (
          <div key={`${layer.type}-${index}`} style={{border: '3px solid #00D9FF', borderRadius: 20, padding: 32, width: '78%', textAlign: 'center', fontSize: layer.type === 'source_citation' ? 30 : 46}}>
            {layer.type === 'source_citation' ? `SOURCE TRACE: ${(layer.source_ids || []).join(', ')}` : layerText(layer)}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

export const SceneComposition: React.FC<Props> = ({timeline, duration}) => {
  const {fps} = useVideoConfig();
  return (
    <AbsoluteFill>
      {timeline.map((scene) => (
        <Sequence key={scene.scene} from={Math.round(scene.start * fps)} durationInFrames={Math.max(1, Math.round((scene.end - scene.start) * fps))}>
          <SceneVisual scene={scene} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
