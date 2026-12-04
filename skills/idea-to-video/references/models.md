# Models used

Everything goes through the Pollinations CLI (`polli gen ...`), which signs in with
`polli auth login`. Live catalogs: `polli models --type image|audio|video`.

| Step | Command | Default model | Needs |
|---|---|---|---|
| Image (slideshow) | `polli gen image` | `black-forest-labs/flux.1-schnell` | free tier |
| Speech | `polli gen audio --voice` | `openai/tts-1` (alloy, echo, fable, onyx, nova, shimmer) | free tier |
| Video (`--mode video`) | `polli gen video --duration 5` | `alibaba/wan-2.2-fast` | paid balance |
| Music (`--music`) | `polli gen audio` | `google/lyria-3-clip-preview` | paid balance |

No Pollinations video model is available on the free tier, which is why slideshow mode
is the default. Swap models with `--image-model`, `--video-model`, `--tts-model`,
`--music-model`. A video model with a clip length other than 5 s needs `CLIP_SECONDS`
changed in `scripts/render.py`.
