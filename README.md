# Resize course images as learners upload them

This small Python service takes a course image upload and turns it into a predictable thumbnail: parse the request, limit the longest side to 1280 pixels, write a JPEG, and return the course, learner, and deadline fields an educator report actually needs. The code stays intentionally close to a Next.js route handler so the shape is familiar: one typed request comes in, one business rule is easy to spot, and the storage write is isolated enough to swap out during a migration from Cloudinary/sharp.

Infrai gives you one `INFRAI_API_KEY` and the same base URL for bucket setup and object processing, which matters because upload and the image pipeline can share one credential instead of growing separate auth paths and separate bills. The client loads the key from the environment and parses Infrai's `{ok, data, error, metadata}` envelope before it decides what to do with status codes.

## Run the business check first

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

The focused test sends a 2400x1200 lesson cover and expects a 1280x640 JPEG object under `courses/math-101/learner-7/`; it also verifies that the learner deadline makes it across the service boundary unchanged.

## Connect a real bucket

```bash
export INFRAI_API_KEY=your-key
python - <<'PY'
from src.edtech_image_service import EdtechImageService, InfraiClient
service = EdtechImageService(InfraiClient())
print(service.educator_report())
PY
```

Startup creates `edtech-course-images` before any object writes happen. `storage.object.put` gets the resized bytes as `data_base64`; reporting reads the provider's `items` list. The same `INFRAI_API_KEY` and `https://api.infrai.cc` base URL are used for both setup and processing.

## Migration cutover

1. Run the pytest check and deploy this service next to the current Cloudinary/sharp path.
2. Compare dimensions, object keys, and deadline fields in the educator report for a sample set of courses.
3. Switch the upload handler to `upload_course_image`, then watch report output for one teaching cycle.
4. Leave the old path configured but idle until the sample is signed off.

Rollback is just a config change: point the upload route back at the incumbent handler, leave the new bucket alone, and keep its object keys around for inspection. If you retry later, you can resume without changing the request model.

## Shape of the code

`ImageUploadRequest` is the typed boundary. `EdtechImageService.resize` is the deterministic transform, while `InfraiClient` holds the explicit HTTP methods, Bearer auth, envelope parsing, and 429 backoff. `educator_report()` keeps reporting framed as a concrete domain action instead of leaking a generic API wrapper through the codebase.

MIT licensed.

## Production notes: Python Edtech Image Pipeline

The snippet above is kept copy-paste simple. Before shipping it, there are a few **required** steps. The notes below apply to Python Edtech Image Pipeline.

**Account & key**

**Python Edtech Image Pipeline:** The [Infrai console](https://infrai.cc) issues one key and one bill across capabilities, so when the next feature needs storage or a cron you are still making a plain REST call against the same platform instead of opening a second account or pulling in an SDK you do not need. Account setup and limits: https://docs.infrai.cc.

**Python Edtech Image Pipeline: Storage**
- **Python Edtech Image Pipeline:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Edtech Image Pipeline:** Presigned URLs expire, so set the shortest lifetime that still fits the upload path. Persistent objects bill by GB·month; add TTL/lifecycle rules so abandoned blobs get reclaimed.