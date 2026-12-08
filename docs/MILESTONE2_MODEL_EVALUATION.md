# Milestone 2 local model evaluation

Evaluated 2026-12-08 against RecallX's current Python/FastEmbed architecture. The project owner has approved opt-in local CLIP and faster-whisper model downloads after an explicit per-install confirmation. No weights were downloaded in this environment; package-network DNS was unavailable.

## Screenshot semantic search

FastEmbed is already in `backend/requirements.txt`, and the installed version exposes `ImageEmbedding`. Its supported-model catalog lists a CLIP vision encoder at about 0.34 GB and a matching CLIP text encoder at about 0.25 GB; the catalog reports MIT for both. Together the pair is approximately 0.59 GB of model weights, before cache/index overhead. The existing BGE text embedding model cannot query CLIP image vectors because their embedding spaces differ; an image-search feature must store both image vectors and compatible text-query vectors, persist model identity and source-file hash, and invalidate vectors when the file changes. The image embedding API and model catalog are documented by [FastEmbed](https://qdrant.github.io/fastembed/examples/Image_Embedding/) and its [supported models list](https://qdrant.github.io/fastembed/examples/Supported_Models/).

Implementation status: opt-in settings action, per-download confirmation in Electron, local app-data storage, pinned revisions and SHA-256 checks, cancellable background download/index jobs, progress reporting, source-hash invalidation, and keyword/OCR fallback are implemented. Pinned revisions: vision `e0c24ed0fa57fa3e4f97f30de74c51d944036ace`, text `7daff83d82d00503801dee6a3cf86a330761b98d`. Hashes and model sizes are encoded in `backend/recallx_api/visual_search.py`. No RecallX accuracy, latency or memory claim is made until the weights are tested against a labeled screenshot fixture on target Windows.

## Speech transcription

`faster-whisper` is the approved optional transcription backend and requires a separate model download. Its upstream CPU benchmark reports that a 13-minute audio sample with the small model in int8 used about 1,477 MB RAM and took 1 minute 42 seconds; this is an upstream, hardware-specific result and is not a RecallX measurement. See the [faster-whisper project and benchmark](https://github.com/SYSTRAN/faster-whisper). Actual RecallX performance must be measured on the user's Windows laptop, with audio duration, model, CPU, peak RSS and timestamps recorded.

Implementation status: optional pinned `faster-whisper==1.2.1` dependency manifest, explicit per-download confirmation, local app-data model storage, SHA-256 validation, cancellable background transcription, timestamped segments, text search integration, source-hash invalidation, transcript removal, and a separate `npm run package:win:transcription` build path are implemented. Model is `Systran/faster-whisper-tiny`, revision `d90ca5fe260221311c53c58e660288d3deb8d356`, with the main weight SHA-256 encoded in `backend/recallx_api/transcription.py`. The standard installer remains lean and reports transcription unavailable. The runtime-enabled build requires installing the optional Python requirements first; package installation was not possible here because package-index DNS failed. No RecallX timing or recognition-accuracy claim is made.

## Current blockers

- `pip install -r backend/requirements-transcription.txt` failed because this environment could not resolve the package index host. The optional runtime is not in the standard installer. A separate runtime-enabled Windows build command exists, but it could not be validated without the optional package install.
- Neither actual model weights nor labeled image/audio fixtures were downloaded, to avoid bypassing the explicit in-app user confirmation. Automated tests use fake encoders/transcription segments and validate persistence, invalidation, and consent gating only.
- Real Windows model download, cancellation, inference, peak memory, and quality validation are pending; instructions are in `docs/WINDOWS_MANUAL_TEST_GUIDE.md`.

## Completion state

The current app remains functional without these optional models: OCR, local text/keyword search, existing semantic text search, perceptual image similarity and coarse color retrieval remain available. Consent-gated CLIP integration is coded. Transcription indexing is coded, but the runtime-enabled packaged Windows build, timestamp navigation in preview, real model inference, and target-device performance/quality validation remain open. Do not mark Milestone 2 complete until those checks pass.
