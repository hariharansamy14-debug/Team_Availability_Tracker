import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.dir.name, "t.db")
        self.client = create_app(self.db).test_client()

    def tearDown(self):
        self.dir.cleanup()

    def test_change_survives_restart(self):
        self.assertEqual(self.client.patch("/members/1", json={"available": False}).status_code, 200)
        members = create_app(self.db).test_client().get("/members").get_json()
        self.assertEqual(len(members), 6)
        self.assertFalse(members[0]["available"])

    def test_bad_requests(self):
        self.assertEqual(self.client.patch("/members/1", json={"available": "no"}).status_code, 400)
        self.assertEqual(self.client.patch("/members/99", json={"available": True}).status_code, 404)

    def test_add_edit_delete(self):
        made = self.client.post("/members", json={"name": "Meena", "role": "Analyst"})
        self.assertEqual(made.status_code, 201)
        url = f"/members/{made.get_json()['id']}"
        self.assertEqual(self.client.patch(url, json={"note": "Lunch"}).get_json()["note"], "Lunch")
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.client.post("/members", json={"name": " "}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
