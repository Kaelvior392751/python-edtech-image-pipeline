from __future__ import annotations

import base64
import json
import os
import time
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from PIL import Image


@dataclass(frozen=True)
class ImageUploadRequest:
    course_id: str
    learner_id: str
    filename: str
    image_base64: str
    deadline: str


@dataclass(frozen=True)
class UploadResult:
    object_key: str
    width: int
    height: int
    deadline: str


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail, self.status = code, detail, status


class InfraiClient:
    def __init__(self, key: Optional[str] = None, base_url: str = "https://api.infrai.cc"):
        self.key = key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")

    def _call(self, method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        for attempt in range(4):
            request = Request(self.base_url + path, data=payload, method=method)
            request.add_header("Authorization", f"Bearer {self.key}")
            request.add_header("Content-Type", "application/json")
            try:
                with urlopen(request, timeout=20) as response:
                    status, raw, headers = response.status, response.read(), response.headers
            except HTTPError as exc:
                status, raw, headers = exc.code, exc.read(), exc.headers
            except URLError as exc:
                if attempt == 3:
                    raise RuntimeError(f"Infrai transport error: {exc.reason}") from exc
                time.sleep(2**attempt)
                continue
            envelope = json.loads(raw.decode("utf-8"))
            if status == 429 and attempt < 3:
                retry_after = headers.get("Retry-After")
                time.sleep(float(retry_after) if retry_after else 2**attempt)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(error.get("code", "REQUEST_FAILED"), error, status)
            return envelope.get("data") or {}
        raise RuntimeError("Infrai request retry limit reached")

    def create_bucket(self, name: str) -> Dict[str, Any]:
        return self._call("POST", "/v1/storage/bucket/create", {"name": name})

    def put_object(self, bucket: str, key: str, data: bytes, content_type: str) -> Dict[str, Any]:
        # This method is the storage.object.put capability used by the workflow.
        return self._call("PUT", f"/v1/storage/object/put/{bucket}/{key}", {
            "data_base64": base64.b64encode(data).decode("ascii"),
            "content_type": content_type,
        })

    def head_object(self, bucket: str, key: str) -> Dict[str, Any]:
        return self._call("GET", f"/v1/storage/object/head/{bucket}/{key}")

    def list_objects(self, bucket: str) -> List[Dict[str, Any]]:
        return self._call("GET", f"/v1/storage/object/list/{bucket}").get("items", [])


class EdtechImageService:
    def __init__(self, client: InfraiClient, bucket: str = "edtech-course-images"):
        self.client, self.bucket = client, bucket
        self.client.create_bucket(bucket)

    @staticmethod
    def resize(image_base64: str, max_side: int = 1280) -> tuple[bytes, int, int]:
        image = Image.open(BytesIO(base64.b64decode(image_base64))).convert("RGB")
        image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format="JPEG", quality=86, optimize=True)
        return output.getvalue(), image.width, image.height

    def upload_course_image(self, request: ImageUploadRequest) -> UploadResult:
        data, width, height = self.resize(request.image_base64)
        safe_name = request.filename.rsplit("/", 1)[-1].replace(" ", "-")
        object_key = f"courses/{request.course_id}/{request.learner_id}/{safe_name}.jpg"
        self.client.put_object(self.bucket, object_key, data, "image/jpeg")
        return UploadResult(object_key, width, height, request.deadline)

    def educator_report(self) -> List[Dict[str, Any]]:
        return self.client.list_objects(self.bucket)
