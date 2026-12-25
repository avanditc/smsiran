# -*- coding: utf-8 -*-
"""
    farazsms.py
    ~~~~~~~~~~~
    Faraz SMS web service client for the smsiran library.
    :license: MIT, see LICENSE for more details.
"""
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

import json
import requests


class APIException(Exception):
    """Raised when the Faraz SMS API returns an error payload or status."""
    pass


class HTTPException(Exception):
    """Raised when the HTTP request fails or the response is not valid JSON."""
    pass


Recipient = Union[str, Sequence[str]]


class FarazSMS(object):
    """Faraz SMS REST client.

    Authentication uses the ``Api-Key`` HTTP header. Username/password
    credentials are not used.
    """

    BASE_URL = "https://api.farazsms.com"
    SIMPLE_PATH = "/ws/v1/sms/simple"
    PATTERN_PATH = "/ws/v1/sms/pattern"

    def __init__(
        self,
        apikey: str,
        line_number: Optional[str] = None,
        number_format: str = "english",
    ) -> None:
        self.apikey = apikey
        self.line_number = line_number
        self.number_format = number_format
        self.host = self.BASE_URL
        self.headers = {
            "Api-Key": self.apikey,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def request_api(self, opts: Mapping[str, Any]) -> Dict[str, Any]:
        """POST JSON to the Faraz SMS API and return the decoded body."""
        url = self.host + opts["path"]
        data = opts["data"]
        try:
            response = requests.post(url, headers=self.headers, json=data)
        except requests.exceptions.RequestException as exc:
            raise HTTPException(exc)

        try:
            payload = json.loads(response.content.decode("utf-8"))
        except (ValueError, AttributeError, UnicodeDecodeError) as exc:
            raise HTTPException(exc)

        if not isinstance(payload, dict):
            raise HTTPException("Faraz SMS API returned a non-object JSON body")

        status = payload.get("status")
        if response.status_code != 200 or status == "error":
            message = payload.get("message") or "HTTP {0}".format(response.status_code)
            raise APIException(message)

        return payload

    def send(self, opts: Mapping[str, Any]) -> Dict[str, Any]:
        """Send a simple SMS via ``POST /ws/v1/sms/simple``."""
        recipients = self._normalize_recipients(
            opts.get("recipients", opts.get("receptor"))
        )
        data = {
            "text": opts["text"] if "text" in opts else opts["message"],
            "recipients": recipients,
            "line_number": self._resolve_line_number(opts),
            "number_format": opts.get("number_format", self.number_format),
        }
        return self.request_api({"path": self.SIMPLE_PATH, "data": data})

    def pattern(self, opts: Mapping[str, Any]) -> Dict[str, Any]:
        """Send a pattern / OTP SMS via ``POST /ws/v1/sms/pattern``."""
        recipient = opts.get("recipient", opts.get("receptor"))
        if isinstance(recipient, (list, tuple)):
            if len(recipient) != 1:
                raise APIException("pattern SMS accepts a single recipient")
            recipient = recipient[0]
        if not recipient:
            raise APIException("recipient is required")

        attributes = opts.get("attributes")
        if attributes is None:
            attributes = {}

        data = {
            "code": opts["code"] if "code" in opts else opts["pattern_code"],
            "attributes": dict(attributes),
            "recipient": recipient,
            "line_number": self._resolve_line_number(opts),
            "number_format": opts.get("number_format", self.number_format),
        }
        return self.request_api({"path": self.PATTERN_PATH, "data": data})

    def otp(
        self,
        MobileNumber: str,
        Code: str,
        pattern_code: str,
        line_number: Optional[str] = None,
        attribute_name: str = "code",
    ) -> Dict[str, Any]:
        """Send an OTP using a Faraz SMS pattern.

        ``attributes`` is sent as ``{attribute_name: Code}``, matching the
        official pattern payload ``{"code": "123456"}``.
        """
        opts = {
            "code": pattern_code,
            "attributes": {attribute_name: Code},
            "recipient": MobileNumber,
        }
        if line_number is not None:
            opts["line_number"] = line_number
        return self.pattern(opts)

    def _resolve_line_number(self, opts: Mapping[str, Any]) -> str:
        line_number = (
            opts.get("line_number")
            or opts.get("linenumber")
            or self.line_number
        )
        if not line_number:
            raise APIException("line_number is required")
        return str(line_number)

    def _normalize_recipients(self, recipients: Optional[Recipient]) -> List[str]:
        if recipients is None:
            raise APIException("recipients is required")
        if isinstance(recipients, str):
            values = [recipients]
        else:
            values = [str(item) for item in recipients]
        if not values:
            raise APIException("recipients is required")
        return values
