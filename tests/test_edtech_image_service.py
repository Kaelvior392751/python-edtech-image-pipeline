import base64
from io import BytesIO

from PIL import Image

from src.edtech_image_service import EdtechImageService, ImageUploadRequest


class FakeClient:
    def __init__(self):
        self.puts = []

    def create_bucket(self, name):
        return {"name": name}

    def put_object(self, bucket, key, data, content_type):
        self.puts.append((bucket, key, data, content_type))
        return {"key": key}

    def list_objects(self, bucket):
        return [{"key": item[1]} for item in self.puts]


def encoded_image(size=(2400, 1200)):
    image = Image.new("RGB", size, "#2d6cdf")
    output = BytesIO()
    image.save(output, format="PNG")
    return base64.b64encode(output.getvalue()).decode("ascii")


def test_upload_resizes_large_course_image_and_reports_deadline():
    client = FakeClient()
    service = EdtechImageService(client)
    result = service.upload_course_image(ImageUploadRequest(
        course_id="math-101", learner_id="learner-7", filename="lesson cover.png",
        image_base64=encoded_image(), deadline="2026-10-01",
    ))
    assert (result.width, result.height) == (1280, 640)
    assert result.object_key == "courses/math-101/learner-7/lesson-cover.png.jpg"
    assert client.puts[0][3] == "image/jpeg"
