// Passes for Mux. Mux plays the video only for somebody who shows a pass that we signed.
import {passMinutes} from './rules.mjs';

/** @param {import('@mux/ts').default} mux */
export const openPasses = (mux, player = 'https://player.mux.com') => {
  const address = (l, tokens) => `${player}/${encodeURIComponent(l.playbackId)}?${new URLSearchParams(tokens)}`;
  return {
    // [guide:passes]
    /** For somebody who paid. The end time is inside the signature, so nobody can move it. */
    full: async l => address(l, await mux.jwt.signPlaybackId(l.playbackId, {
      type: ['video', 'thumbnail', 'storyboard'], expiration: `${passMinutes(l.minutes)}m`,
    })),
    /** For everybody: the same video, but only its first seconds. */
    taste: async l => address(l, await mux.jwt.signPlaybackId(l.playbackId, {
      type: [['video', {asset_start_time: '0', asset_end_time: String(l.taste)}], 'thumbnail'], expiration: '1h',
    })),
    // [/guide:passes]
  };
};
