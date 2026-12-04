/**
 * StadiumIQ Fan App — venue configuration hook.
 * In production the venue ID comes from the fan's ticket QR data
 * or the URL path. For dev/demo it defaults to demo_stadium.
 */
export const VENUE_ID =
  import.meta.env.VITE_VENUE_ID ??
  new URLSearchParams(window.location.search).get('venue') ??
  'demo_stadium';
