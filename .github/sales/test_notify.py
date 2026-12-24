import unittest
import json
import base64
from unittest.mock import patch
import notify as n

games = {"studio.game": "Game"}
event = {"packageName": "studio.game", "oneTimeProductNotification":
         {"notificationType": 1, "purchaseToken": "example", "sku": "full"}}
sale = {"orderId": "123", "purchaseStateContext": {"purchaseState": "PURCHASED"},
        "productLineItem": [{"productId": "full"}]}


class Tests(unittest.TestCase):
    def test_replay(self):
        with patch.object(n, "api", return_value=sale), patch.object(n, "send") as send:
            n.process(event, games)
            n.process(event, games)
            self.assertEqual(send.call_args_list[0], send.call_args_list[1])

    def test_skip(self):
        with patch.object(n, "api", return_value={"testPurchaseContext": {}}), patch.object(n, "send") as send:
            n.process(event, games)
            n.process({"testNotification": {}}, games)
            send.assert_not_called()

    def test_pending(self):
        pending = {"purchaseStateContext": {"purchaseState": "PENDING"}}
        msg = {"message": {"data": base64.b64encode(json.dumps(event).encode())}, "ackId": "a"}
        with patch.dict(n.env, GAMES=json.dumps(games), SUB="projects/p/subscriptions/s",
                        MAIL_KEY="k", MAIL_TO="t", ACCESS="a", SMOKE="false"):
            with patch.object(n, "api", side_effect=[{"receivedMessages": [msg]}, pending]) as api, patch.object(n, "send") as send:
                self.assertEqual(n.main(), 0)
                self.assertEqual(api.call_count, 2)
                send.assert_not_called()

    def test_delivery(self):
        msg = {"message": {"data": base64.b64encode(json.dumps(event).encode())}, "ackId": "a"}
        with patch.dict(n.env, GAMES=json.dumps(games), SUB="projects/p/subscriptions/s",
                        MAIL_KEY="k", MAIL_TO="t", ACCESS="a", SMOKE="false"):
            for error in [None, TimeoutError()]:
                with patch.object(n, "api", side_effect=[{"receivedMessages": [msg]}, sale, {}]) as api, patch.object(n, "send", side_effect=error):
                    self.assertEqual(n.main(), int(bool(error)))
                    self.assertEqual(api.call_count, 2 if error else 3)
                    if not error:
                        self.assertTrue(api.call_args.args[0].endswith(":acknowledge"))

    def test_empty_queue(self):
        with patch.dict(n.env, GAMES=json.dumps(games), SUB="projects/p/subscriptions/s",
                        MAIL_KEY="k", MAIL_TO="t", ACCESS="a", SMOKE="false"):
            with patch.object(n, "api", side_effect=TimeoutError()) as api:
                self.assertEqual(n.main(), 0)
                self.assertGreater(api.call_args.kwargs["timeout"], 20)
            with patch.object(n, "api", side_effect=n.HTTPError("", 403, "", None, None)):
                self.assertRaises(n.HTTPError, n.main)
