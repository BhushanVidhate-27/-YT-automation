import React from 'react';
import {Composition} from 'remotion';
import {StickmanPilot} from './stickman';
export const Root: React.FC = () => <Composition id="StickmanPilot" component={StickmanPilot} durationInFrames={300} fps={30} width={1280} height={720}/>;
