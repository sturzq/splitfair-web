import os
import tempfile
import unittest

from app import create_app


class AppTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        app = create_app({"TESTING": True,
                          "DATABASE": os.path.join(self.folder.name, "test.db")})
        self.client = app.test_client()
        self.client.get("/")
        with self.client.session_transaction() as session:
            self.token = session["csrf_token"]
        self.post("/groups", name="Trip")
        self.post("/groups/1/members", name="Ana")
        self.post("/groups/1/members", name="Radu")

    def tearDown(self):
        self.folder.cleanup()

    def post(self, url, **data):
        data["csrf_token"] = self.token
        return self.client.post(url, data=data, follow_redirects=True)

    def api(self):
        return self.client.get("/api/groups/1").get_json()

    def add_dinner(self, **changes):
        data = {"description": "Dinner", "amount": "50", "payer": "1",
                "participants": ["1", "2"], **changes}
        return self.post("/groups/1/expenses", **data)

    def test_expense_creates_a_debt(self):
        self.add_dinner()
        self.assertEqual(self.api()["payments"],
                         [{"from": "Radu", "to": "Ana", "amount": "25.00"}])

    def test_mark_paid_only_counts_once(self):
        self.add_dinner()
        for _ in range(2):
            self.post("/groups/1/payments", debtor=2, creditor=1, cents=2500)
        self.assertEqual(self.api()["balances"], {"Ana": "0.00", "Radu": "0.00"})

    def test_delete_expense(self):
        self.add_dinner()
        self.post("/groups/1/expenses/1/delete")
        self.assertEqual(self.api()["payments"], [])

    def test_duplicate_name_is_refused(self):
        page = self.post("/groups/1/members", name="ana")
        self.assertIn(b"already in the group", page.data)

    def test_outsider_cannot_be_added_to_an_expense(self):
        self.add_dinner(participants=["99"])
        self.assertEqual(self.api()["payments"], [])

    def test_post_without_token_is_refused(self):
        response = self.client.post("/groups", data={"name": "x"})
        self.assertEqual(response.status_code, 400)

    def test_csv_export_neutralises_formulas(self):
        self.add_dinner(description="=1+1")
        text = self.client.get("/groups/1/export.csv").get_data(as_text=True)
        self.assertIn("'=1+1", text)

    def test_missing_group(self):
        self.assertEqual(self.client.get("/groups/999").status_code, 404)
