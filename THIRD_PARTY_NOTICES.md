# Third-party software and model notices

RecallX is distributed under the GNU Affero General Public License, version 3.0. This project license does not replace the terms that apply to bundled libraries or downloaded models. The Windows package includes the backend executable and its Python dependencies; users should keep this notice and the top-level [`LICENSE`](LICENSE) with copies of RecallX.

## Direct runtime dependencies

| Component | License | Use |
|---|---|---|
| React and React DOM | MIT | Desktop interface |
| Lucide React | ISC | Interface icons |
| Electron | MIT | Desktop shell |
| FastAPI | MIT | Local API |
| Uvicorn | BSD-3-Clause | Local API server |
| PyMuPDF / MuPDF | GNU AGPLv3 or Artifex commercial license | PDF reading and rendering. This project uses the AGPLv3 option; see [PyMuPDF licensing](https://pymupdf.io/licensing). |
| RapidOCR | Apache-2.0 | Local OCR; upstream also publishes separate notices for OCR model assets |
| ONNX Runtime | MIT | Local OCR inference |
| FastEmbed | Apache-2.0 | Local embedding retrieval |
| Watchdog | Apache-2.0 | Local file-system monitoring |
| HTTPX | BSD-3-Clause | Loopback/local-model HTTP clients |
| NumPy | BSD-3-Clause, 0BSD, MIT, Zlib, and CC0 components | Vector operations |
| Vite | MIT | Frontend build tooling |
| TypeScript | Apache-2.0 | Type checking and build tooling |
| PyInstaller | GPLv2-or-later with a special exception for generated distributions | Bundles the local Python API executable |

The `backend/requirements.txt`, `backend/requirements-build.txt`, `package.json`, and `package-lock.json` files identify dependency constraints and versions. Each desktop build generates `THIRD_PARTY_LICENSES.csv` from the npm lockfile and installed Python distributions and bundles distinct license texts under `LICENSES/`. The report is generated from the current build environment; review it for accuracy and confirm upstream notices when changing dependencies before public release.

## Optional model weights

| Model | License / source | Download behavior |
|---|---|---|
| `BAAI/bge-small-en-v1.5` | MIT, [official model card](https://huggingface.co/BAAI/bge-small-en-v1.5) | Downloaded to RecallX's local app-data cache only when meaning search is enabled; remove it from Privacy Center. |
| `qwen2.5:1.5b-instruct` | Apache-2.0, [official model card](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) | Optional; installed and removed through Ollama, separately from RecallX. |

The optional Ollama application has its own license and distribution terms. RapidOCR's upstream model notices are available in its [model licenses inventory](https://github.com/RapidAI/RapidOCR/blob/main/python/MODEL_LICENSES.md). Model terms can differ from library terms; check upstream sources when changing a model.
