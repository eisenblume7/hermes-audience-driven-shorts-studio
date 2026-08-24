import {Composition, Folder, registerRoot} from 'remotion';
import React from 'react';
import {SceneComposition} from './SceneComposition';

export const Root: React.FC = () => (
  <Folder name="Hermes Shorts">
    <Composition
      id="ShortsVideo"
      component={SceneComposition}
      width={1080}
      height={1920}
      fps={30}
      durationInFrames={30}
      defaultProps={{timeline: [], duration: 1, style: 'cyber-documentary'}}
    />
  </Folder>
);

registerRoot(Root);
