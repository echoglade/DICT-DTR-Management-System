import unittest
from unittest.mock import patch

from database.DB_connection import get_connection, test_connection


class TestDbConnection(unittest.TestCase):
    @patch("database.DB_connection.mysql.connector.connect")
    def test_get_connection_uses_editorconfig_settings(self, mock_connect):
        get_connection()
        self.assertTrue(mock_connect.called)

    @patch("database.DB_connection.mysql.connector.connect")
    def test_test_connection_returns_true_when_connected(self, mock_connect):
        mock_conn = mock_connect.return_value
        mock_conn.is_connected.return_value = True

        self.assertTrue(test_connection())
        mock_conn.close.assert_called_once()

    def test_real_connection(self):
        # Integration check against the actual MySQL server configured in .editorconfig
        self.assertTrue(test_connection())


if __name__ == "__main__":
    unittest.main()
