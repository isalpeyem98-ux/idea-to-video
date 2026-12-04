# Models used

All calls go to `https://gen.pollinations.ai` with `Authorization: Bearer $POLLINATIONS_API_KEY`.
Live catalogs (no key needed): `/video/models`, `/audio/models`.

| Step | Endpoint | Default model | Notes |
|---|---|---|---|
| Video | `GET /video/{prompt}?model=&duration=5` | `alibaba/wan-2.2-fast` | silent 5 s MP4, ~0.01 pollen/s, paid-only |
| Speech | `GET /audio/{text}?model=&voice=` | `openai/tts-1` | voices: alloy, echo, fable, onyx, nova, shimmer |
| Music | `GET /audio/{prompt}?model=` | `google/lyria-3-clip-preview` | flat-rate 30 s clip, paid-only |

Swap models with `--video-model`, `--tts-model`, `--music-model`. A model with a
different fixed clip length than 5 s needs `CLIP_SECONDS` changed in `scripts/render.py`.
The generated MP4 is a plain binary response; error bodies are JSON.
