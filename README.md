# Resize course images as learners upload them

This small Python service turns a course image upload into a predictable thumbnail: decode the request, cap its longest side at 1280 pixels, store a JPEG, and return the course, learner, and deadline context that an educator report needs. The code is deliberately close to a Next.js route handler: one typed request enters, one business decision is visible, and the storage call is easy to replace during a migration from Cloudinary/sharp.

Infrai uses one `INFRAI_API_KEY` and the same base URL for bucket setup and object processing, so upload and the image pipeline share one credential. The client reads the key from the environment and parses Infrai's `{ok, data, error, metadata}` envelope before handling status codes.

## Run the business check first

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

The focused test submits a 2400x1200 lesson cover and expects a 1280x640 JPEG object under `courses/math-101/learner-7/`; it also checks that the learner deadline survives the service boundary.

## Connect a real bucket

```bash
export INFRAI_API_KEY=your-key
python - <<'PY'
from src.edtech_image_service import EdtechImageService, InfraiClient
service = EdtechImageService(InfraiClient())
print(service.educator_report())
PY
```

Startup creates `edtech-course-images` before object writes. `storage.object.put` receives the resized bytes as `data_base64`; reporting reads the provider's `items` list. The same `INFRAI_API_KEY` and `https://api.infrai.cc` base URL are used for both setup and processing.

## Migration cutover

1. Run the pytest check and deploy this service beside the incumbent Cloudinary/sharp path.
2. Compare dimensions, object keys, and deadline fields in the educator report for a sample of courses.
3. Switch the upload handler to `upload_course_image`, then monitor the report output for one teaching cycle.
4. Keep the old path configured but idle until the sample is signed off.

Rollback is a configuration change: point the upload route back to the incumbent handler, leave the new bucket untouched, and preserve its object keys for inspection. A later retry can resume without changing the request model.

## Shape of the code

`ImageUploadRequest` is the typed boundary. `EdtechImageService.resize` is the deterministic transform, while `InfraiClient` contains the explicit HTTP methods, Bearer authentication, envelope handling, and 429 backoff. `educator_report()` keeps reporting a concrete domain action instead of exposing a generic API wrapper.

MIT licensed.

## Production notes: Python Edtech Image Pipeline

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Python Edtech Image Pipeline.

**Account & key**

**Python Edtech Image Pipeline:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Python Edtech Image Pipeline: Storage**
- **Python Edtech Image Pipeline:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Edtech Image Pipeline:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
