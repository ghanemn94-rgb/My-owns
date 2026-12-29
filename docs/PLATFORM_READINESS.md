# Platforms and resources

"Account" means what this work could see. Existing accounts of the owner elsewhere were not checked.

## Already used

| Platform | Purpose | Account | Integration | Credentials | Free tier | Monthly cost | Phase | Next |
|---|---|---|---|---|---|---|---|---|
| [GitHub](https://github.com) | Code | Yes | Works | – | Yes | 0 | 1 | Decide on private |
| [Claude API](https://platform.claude.com) | Review and coach | Not checked | Coded, never live | `ANTHROPIC_API_KEY` | Credit with Max or Ultra | See UNIT_ECONOMICS | 1 | Owner claims credit |
| [FFmpeg](https://ffmpeg.org/documentation.html), [OpenCV](https://docs.opencv.org/) | Video | – | Works | – | Open source | 0 | 1 | – |
| [rtmlib](https://github.com/Tau-J/rtmlib) | Pose and people | – | Works | – | Apache-2.0 | 0 | 1 | Check weights |
| Supertonic, VoxCPM2 | Voice | – | Works | – | Open | 0 | 1 | Voice-over in film |

## Needed for the pilot, each needs approval

| Platform | Purpose | Account | Integration | Credentials | Free tier | Monthly cost | Phase | Next |
|---|---|---|---|---|---|---|---|---|
| Server | Host | None | None | SSH | – | about SAR 155 (third party) | 1 | Legal answer on location first |
| Domain and email | Address, reset links | None | None | Mail key | Some | to be priced | 1 | Choose |
| [GitHub Actions](https://docs.github.com/en/actions) | Tests on push | With GitHub | None | – | Yes for public | 0 | 1 | Add workflow |

## Later

| Platform | Why not now | Phase |
|---|---|---|
| [Supabase](https://supabase.com/docs) | SQLite covers one server. Pro is about USD 25 a month | 2 |
| [Cloudflare R2](https://developers.cloudflare.com/r2/) | Small video volume | 2 |
| [RevenueCat](https://www.revenuecat.com/docs/), Moyasar or Tap | No price test yet. Moyasar gives prices by quote | 2 |
| [Expo](https://docs.expo.dev/) and React Native | The web works for the pilot | 2 |
| [Modal](https://modal.com/docs), [RunPod](https://docs.runpod.io/) | Clips run on CPU. Consider for full matches | 2 |
| [PostHog](https://posthog.com/docs), [Sentry](https://docs.sentry.io/) | Our tables answer the pilot questions. Sentry is worth adding with hosting | 2 |
| [WhatsApp](https://developers.facebook.com/docs/whatsapp/pricing) | Policy risk | 2 |
| [Gemini](https://ai.google.dev/gemini-api/docs/video-understanding), [OpenAI](https://platform.openai.com/docs/) | Second provider, second privacy review. Compare on the labelled clips if Claude falls short | 2 |
| [Runway](https://docs.dev.runwayml.com/), [Kling](https://klingai.com/) | See CONTENT_LIBRARY | 3 |
| [CVAT](https://docs.cvat.ai/), [Roboflow](https://docs.roboflow.com/) | CVAT can run locally when labelling starts | 1 or 2 |
| [n8n](https://docs.n8n.io/), Hermes | No need shown | – |
| [Three.js](https://threejs.org/docs/), [Remotion](https://www.remotion.dev/docs/) | 2D drawings are enough | 3 |

## Not suitable as they are

| Tool | Reason |
|---|---|
| [Ultralytics YOLO](https://www.ultralytics.com/license) | AGPL-3.0 or a paid licence. The current detector avoids this |
| TrackNet-type ball trackers | Need training data we do not have |

## Knowledge and data sources

Rights and links for each are in the shared files: `coaching-kb/data/sources.yaml` and `datasets/DATASET_REGISTRY.md`.
