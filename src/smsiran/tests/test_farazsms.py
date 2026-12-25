# -*- coding: utf-8 -*-
import json
import unittest

try:
    from unittest.mock import Mock, patch
except ImportError:  # pragma: no cover
    from mock import Mock, patch

import requests

from smsiran.farazsms import APIException, FarazSMS, HTTPException


SUCCESS_BODY = {
    "status": "success",
    "message": "",
    "data": {
        "id": 6976329,
        "type": "simple",
        "status": "in-queue",
        "metadata": {},
        "schedule": None,
    },
}


def _response(status_code=200, payload=None, content=None):
    response = Mock()
    response.status_code = status_code
    if content is None:
        body = SUCCESS_BODY if payload is None else payload
        content = json.dumps(body).encode("utf-8")
        response.json.return_value = body
    response.content = content
    return response


class FarazSMSTestCase(unittest.TestCase):
    def setUp(self):
        self.apikey = "test-api-key"
        self.line_number = "90008361"
        self.client = FarazSMS(self.apikey, line_number=self.line_number)

    def test_constructor_sets_api_key_headers_and_base_url(self):
        self.assertEqual(self.client.apikey, self.apikey)
        self.assertEqual(self.client.host, "https://api.farazsms.com")
        self.assertEqual(self.client.headers["Api-Key"], self.apikey)
        self.assertEqual(self.client.headers["Content-Type"], "application/json")
        self.assertEqual(self.client.headers["Accept"], "application/json")
        self.assertNotIn("username", self.client.headers)
        self.assertNotIn("password", self.client.headers)

    @patch("smsiran.farazsms.requests.post")
    def test_send_posts_simple_sms_payload(self, mock_post):
        mock_post.return_value = _response()

        result = self.client.send(
            {
                "text": "hello, world!",
                "recipients": ["09120000000"],
                "line_number": self.line_number,
                "number_format": "english",
            }
        )

        mock_post.assert_called_once_with(
            "https://api.farazsms.com/ws/v1/sms/simple",
            headers={
                "Api-Key": self.apikey,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "text": "hello, world!",
                "recipients": ["09120000000"],
                "line_number": self.line_number,
                "number_format": "english",
            },
        )
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["data"]["id"], 6976329)

    @patch("smsiran.farazsms.requests.post")
    def test_send_wraps_single_recipient_and_defaults_number_format(self, mock_post):
        mock_post.return_value = _response()

        self.client.send({"text": "hello", "recipients": "09120000000"})

        posted = mock_post.call_args[1]["json"]
        self.assertEqual(posted["recipients"], ["09120000000"])
        self.assertEqual(posted["line_number"], self.line_number)
        self.assertEqual(posted["number_format"], "english")

    @patch("smsiran.farazsms.requests.post")
    def test_pattern_posts_otp_payload(self, mock_post):
        mock_post.return_value = _response(
            payload={
                "status": "success",
                "message": "",
                "data": {
                    "id": 6976329,
                    "type": "pattern",
                    "status": "in-queue",
                    "metadata": {},
                    "schedule": None,
                },
            }
        )

        result = self.client.pattern(
            {
                "code": "pattern-code",
                "attributes": {"code": "123456"},
                "recipient": "09120000000",
                "line_number": self.line_number,
                "number_format": "english",
            }
        )

        mock_post.assert_called_once_with(
            "https://api.farazsms.com/ws/v1/sms/pattern",
            headers={
                "Api-Key": self.apikey,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "code": "pattern-code",
                "attributes": {"code": "123456"},
                "recipient": "09120000000",
                "line_number": self.line_number,
                "number_format": "english",
            },
        )
        self.assertEqual(result["data"]["type"], "pattern")

    @patch("smsiran.farazsms.requests.post")
    def test_otp_sends_pattern_attributes(self, mock_post):
        mock_post.return_value = _response()

        self.client.otp("09120000000", "123456", "pattern-code")

        posted = mock_post.call_args[1]["json"]
        self.assertEqual(mock_post.call_args[0][0], "https://api.farazsms.com/ws/v1/sms/pattern")
        self.assertEqual(
            posted,
            {
                "code": "pattern-code",
                "attributes": {"code": "123456"},
                "recipient": "09120000000",
                "line_number": self.line_number,
                "number_format": "english",
            },
        )

    @patch("smsiran.farazsms.requests.post")
    def test_api_error_status_raises_api_exception(self, mock_post):
        mock_post.return_value = _response(
            status_code=401,
            payload={"status": "error", "message": "Api-Key not valid", "data": None},
        )

        with self.assertRaises(APIException) as ctx:
            self.client.send({"text": "hello", "recipients": ["09120000000"]})
        self.assertIn("Api-Key not valid", str(ctx.exception))

    @patch("smsiran.farazsms.requests.post")
    def test_request_exception_raises_http_exception(self, mock_post):
        mock_post.side_effect = requests.exceptions.ConnectionError("network down")

        with self.assertRaises(HTTPException):
            self.client.send({"text": "hello", "recipients": ["09120000000"]})

    @patch("smsiran.farazsms.requests.post")
    def test_invalid_json_raises_http_exception(self, mock_post):
        mock_post.return_value = _response(content=b"not-json")

        with self.assertRaises(HTTPException):
            self.client.pattern(
                {
                    "code": "pattern-code",
                    "attributes": {"code": "123456"},
                    "recipient": "09120000000",
                }
            )

    def test_send_requires_recipients(self):
        with self.assertRaises(APIException):
            self.client.send({"text": "hello"})

    def test_send_requires_line_number_when_no_default(self):
        client = FarazSMS(self.apikey)
        with self.assertRaises(APIException):
            client.send({"text": "hello", "recipients": ["09120000000"]})

    def test_pattern_rejects_multiple_recipients(self):
        with self.assertRaises(APIException):
            self.client.pattern(
                {
                    "code": "pattern-code",
                    "attributes": {"code": "123456"},
                    "recipient": ["09120000000", "09120000001"],
                }
            )


class FarazSMSPackageExportTestCase(unittest.TestCase):
    def test_package_exports_farazsms(self):
        import smsiran

        self.assertTrue(hasattr(smsiran, "FarazSMS"))
        self.assertIs(smsiran.FarazSMS, FarazSMS)


if __name__ == "__main__":
    unittest.main()
