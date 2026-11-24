import React from 'react';
import {AbsoluteFill,interpolate,useCurrentFrame} from 'remotion';

/** Deterministic vector rig: all movement is frame-derived, not random or image pan/zoom. */
export const StickmanPilot: React.FC = () => {
 const frame=useCurrentFrame();
 const walking=frame>50 && frame<220;
 const stride=walking?Math.sin(frame*0.23)*28:0;
 const x=interpolate(frame,[0,50,220,299],[330,330,890,890],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
 const blink=frame%103>=99;
 const mouth=Math.abs(Math.sin(frame*0.31))*11+2;
 const wave=Math.sin(frame*0.13)*16;
 return <AbsoluteFill style={{background:'linear-gradient(#b9e7ff 0%,#f6f3d8 72%,#88bd75 72%)'}}>
  <svg viewBox="0 0 1280 720" width="100%" height="100%" aria-label="Animated talking stickman walking through a landscape">
   <circle cx="1030" cy="140" r="60" fill="#ffe9a1"/>
   <path d="M0 525 Q260 480 520 525 T1280 510 L1280 720 L0 720" fill="#76ae65"/>
   <g transform={`translate(${x},0)`} stroke="#141414" strokeWidth="11" strokeLinecap="round" strokeLinejoin="round" fill="none">
    <circle cx="0" cy="305" r="60" fill="#fff"/>
    <path d="M0 365 L0 520"/>
    <path d={`M0 410 L-70 ${470+wave}`}/>
    <path d={`M0 410 L65 ${465-wave}`}/>
    <path d={`M0 520 L${-55+stride} 635`}/>
    <path d={`M0 520 L${55-stride} 635`}/>
   </g>
   <g transform={`translate(${x},0)`} fill="#141414">
    {blink?<><path d="M-34 292 h21" stroke="#141414" strokeWidth="5"/><path d="M12 292 h21" stroke="#141414" strokeWidth="5"/></>:<><ellipse cx="-22" cy="291" rx="6" ry="11"/><ellipse cx="23" cy="291" rx="6" ry="11"/></>}
    <ellipse cx="0" cy="325" rx="10" ry={mouth}/>
   </g>
   <text x="60" y="100" fontFamily="sans-serif" fontSize="42" fontWeight="bold" fill="#182d38">An adventure begins...</text>
  </svg>
 </AbsoluteFill>;
};
