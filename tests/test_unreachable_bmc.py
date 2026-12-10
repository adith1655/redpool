# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Asama Inc.

"""An unreachable BMC answers 502 or 504, and the log says why."""

from __future__ import annotations

import socket
import unittest
from unittest.mock import PropertyMock, patch

from redpool.config import cfg
from redpool.proxy import RedfishProxy

AUTH_HEADERS = {
    "anonymous": {},
    "basic": {"Authorization": "Basic dXNlcjpwYXNz"},
    "token": {"X-Auth-Token": "token"},
}
PATHS = (
    "/redfish/v1/",
    "/redfish/v1/Systems/1",
    "/redfish/v1/SessionService/Sessions",
)


def _closed_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class UnreachableBmcTests(unittest.TestCase):
    def _get(self, port: int, path: str, headers: dict) -> tuple:
        return RedfishProxy().proxy_request(
            path=path,
            method="GET",
            redfish_endpoint=f"http://127.0.0.1:{port}",
            headers=headers,
        )

    def test_refused_connection_is_bad_gateway(self) -> None:
        port = _closed_port()
        for auth, headers in AUTH_HEADERS.items():
            for path in PATHS:
                with self.subTest(auth=auth, path=path):
                    _, _, status, norm_status, _ = self._get(port, path, headers)
                    self.assertEqual((status, norm_status), (502, "error"))

    def test_silent_bmc_is_gateway_timeout(self) -> None:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen(16)  # accepts the TCP connection, never answers
            with patch.object(
                type(cfg), "backend_request_timeout", new_callable=PropertyMock
            ) as timeout:
                timeout.return_value = (1, 0.2)
                _, _, status, _, _ = self._get(
                    sock.getsockname()[1], "/redfish/v1/Systems/1", {}
                )
        self.assertEqual(status, 504)

    def test_log_names_the_cause(self) -> None:
        with self.assertLogs("redpool.proxy", "ERROR") as logs:
            self._get(_closed_port(), "/redfish/v1/Systems/1", AUTH_HEADERS["basic"])
        self.assertIn("ConnectionError", "\n".join(logs.output))


if __name__ == "__main__":
    unittest.main()
