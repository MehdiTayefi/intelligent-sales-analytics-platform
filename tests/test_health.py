import unittest

from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


class HealthTests(unittest.IsolatedAsyncioTestCase):
    async def test_health(self) -> None:
        transport = ASGITransport(app=create_app(Settings()))
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
