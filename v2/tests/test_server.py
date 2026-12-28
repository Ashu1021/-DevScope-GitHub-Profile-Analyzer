import hashlib
import unittest
from unittest.mock import MagicMock, call, patch

import server


class LauncherTests(unittest.TestCase):
    @patch("server.webbrowser.open")
    @patch("server.urlopen")
    @patch("server.DevScopeServer")
    def test_older_open_app_does_not_hide_new_home_page(self, bind, request, launch):
        fresh = MagicMock()
        bind.side_effect = [OSError(), fresh]
        response = request.return_value.__enter__.return_value
        response.headers = {}
        response.read.return_value = b'{"app":"DevScope-2"}'

        result = server.open_server(server.PORT, b"home", True)

        self.assertIs(result, fresh)
        self.assertEqual(fresh.page, b"home")
        self.assertEqual(fresh.ui_id, hashlib.sha256(b"home").hexdigest())
        self.assertEqual(bind.call_args, call((server.HOST, server.PORT + 1), server.Handler))
        launch.assert_not_called()

    @patch("server.webbrowser.open")
    @patch("server.urlopen")
    @patch("server.DevScopeServer", side_effect=OSError())
    def test_reopens_matching_app_at_its_existing_address(self, bind, request, launch):
        response = request.return_value.__enter__.return_value
        response.headers = {"X-DevScope-UI": hashlib.sha256(b"home").hexdigest()}
        response.read.return_value = b'{"app":"DevScope-2"}'

        self.assertIsNone(server.open_server(server.PORT, b"home", True))
        bind.assert_called_once()
        launch.assert_called_once_with(f"http://{server.HOST}:{server.PORT}/")
