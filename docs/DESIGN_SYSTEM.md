# StreamQuest interface design system

The stream room uses a cream carousel surrounded by dark surfaces and a lime action color. The carousel adapts the supplied Orbit reference through a circular illustration, changing accent arc, two-weight title, detail card, and thumbnail controls. The gamepad, challenge, vote, and trophy illustrations use CSS and the existing Lucide icons.

## Tokens and behavior

Totals and countdowns use tabular numerals. Visible labels carry the meaning of status colors. The carousel supports previous and next buttons, direct card selection, arrow keys, Home and End, and horizontal touch gestures on the illustration. It respects `prefers-reduced-motion` and leaves vertical page scrolling available. Interactive controls have visible focus, and dialogs retain Escape and focus restoration.

Financial UI identifies the current network and displays amounts in the quest's recorded reward asset. SQUSD deployments label rewards as test tokens, and SOL deployments describe wrapped SOL escrow and settlement. Voting, eligible queue items, timers, results and room events come from the API. Pending on-chain coordinator/streamer actions stay distinct from finalized outcomes.

## Routes and reusable UI

The public welcome page at `/` introduces challenges, voting, and results across games. White Liquid Glass surfaces use translucent neutral fills, light edges, blur, and white focus rings. The day and night footage keeps its color around the edges, with localized shading behind the headline. Scrolling shifts the backdrop and brings the lower cards into view. The video has a pause control, on-demand night loading, and a reduced-motion fallback. The primary action opens `/enter`. [Elsewhere hero reference](https://preview.21st.dev/%40gughigug/components/elsewhere-hero)

The quest explanation uses a full-width dusk sky that blends with the hero and footer. The vertical line advances as the reader scrolls, highlighting each marker and glass card in order. The cards alternate on desktop and stack beside a left rail on mobile. The sky and content stay visible when reduced motion is enabled or animation is unavailable.

The shared brand link displays the supplied StreamQuest wordmark on welcome, game and room navigation. The collapsed room navigation uses the symbol crop. The original asset is `apps/web/public/brand/streamquest-logo.png`.

The two-row gallery at `/enter` supports looping horizontal drag, previous and next buttons, and a text index. Each game opens `/games/[game]` with published broadcast rooms and the creator form. The watch route `/games/[game]/[streamId]` uses the provider player and external link. GTA V broadcasts also show the quest interface. [Phantom Infinite Gallery by Alok](https://21st.dev/@aloksivastava1025/components/cue-phantom-infinite-gallery)

Gallery artwork is publisher promotional media. GTA VI uses Rockstar Games' Jason and Lucia 01 artwork. The other images are publisher-supplied Steam library art. [Rockstar Games artwork](https://www.rockstargames.com/VI/media/artwork-wallpapers) · [GTA V](https://store.steampowered.com/app/3240220/) · [Cyberpunk 2077](https://store.steampowered.com/app/1091500/) · [Counter-Strike 2](https://store.steampowered.com/app/730/) · [Apex Legends](https://store.steampowered.com/app/1172470/) · [Forza Horizon 5](https://store.steampowered.com/app/1551360/)

Published GTA V broadcasts include the carousel, responsive section navigation, quest search, wallet controls, real quest queue, funding form, role-specific quest actions, evidence and verification controls, settlement actions, and room activity. The video panel indicates when a creator video source is unavailable. The reusable carousel lives in `apps/web/src/components/ui/quest-orbit-carousel.tsx`. The former standalone `/room` route redirects to `/enter`.

At 820 px and narrower, navigation becomes a drawer. At 615 px and narrower, the stream, queue, round result, and activity panels stack in reading order. The carousel adapts to its own container width. The latest local browser check recorded no horizontal page overflow at 1440, 1024, 900, 768, 600, 390, and 320 px.

When a GTA V room has video, the player appears above the Orbit guide. Its glass panel starts at the top right. Drag the header grip to move it, use the chevron to collapse or expand it, or drag the bottom corner to resize it. Both grips also support arrow keys. The panel scrolls when the content exceeds the available video area. The list shows funded challenges and includes the countdown, eligible choices and recorded counts during voting.

The `+` button opens name, rules and amount fields in the panel. GTA V funds the configured test reward asset through the existing wallet-approved and finalized quest flow. Additional race conditions require manual review. Other games show saved community proposals and label their optional amounts as unfunded suggestions in their original unit.

Watch controls use white translucent gradients, light borders and blurred video behind the player overlay. A connected room owner uses the panel to manage voting and make challenge decisions. Viewers use the panel to create challenges and vote. The StreamQuest fullscreen action expands the complete stage, including the panel and wallet selector, with a viewport-sized fallback. [Fullscreen API](https://developer.mozilla.org/en-US/docs/Web/API/Element/requestFullscreen) · [YouTube player parameters](https://developers.google.com/youtube/player_parameters)

The fullscreen button stays in the lower-right corner above the provider playback controls in both inline and fullscreen viewing. Its icon changes on entry, and its accessible label describes the current action.
