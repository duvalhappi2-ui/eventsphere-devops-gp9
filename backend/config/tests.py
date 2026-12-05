from django.test import TestCase


class ProjectUrlsTests(TestCase):
    def test_home(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(), {"name": "EventSphere API", "docs": "/api/docs/"}
        )

    def test_schema(self):
        response = self.client.get("/api/schema/")
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn("/api/checkin/scan/", content)
        self.assertIn("/api/auth/login/", content)

    def test_swagger_ui(self):
        response = self.client.get("/api/docs/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"swagger", response.content.lower())
