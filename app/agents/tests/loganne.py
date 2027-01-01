import os
import subprocess
import sys
from unittest.mock import patch

import requests
from django.conf import settings
from django.test import SimpleTestCase

from agents.loganne import loganneRequest


@patch.dict(os.environ, {"SYSTEM": "lucos_contacts"})
class LoganneTest(SimpleTestCase):

	def send(self, **kwargs):
		with patch("requests.post", **kwargs) as post, patch("builtins.print") as log:
			loganneRequest({"type": "contactUpdated"})
		return post, log

	def test_key_is_sent(self):
		response = requests.Response()
		response.status_code = 202
		post, log = self.send(return_value=response)
		self.assertEqual(post.call_args.args[0], settings.LOGANNE_ENDPOINT)
		self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer test")
		self.assertFalse(post.call_args.kwargs["allow_redirects"])
		self.assertEqual(post.call_args.kwargs["timeout"], 5)
		log.assert_not_called()

	def test_rejected_event_is_logged(self):
		response = requests.Response()
		response.status_code = 401
		post, log = self.send(return_value=response)
		log.assert_called_once_with("Error from Loganne: status 401 for contactUpdated event")

	def test_exception_message_is_not_logged(self):
		post, log = self.send(side_effect=requests.exceptions.InvalidHeader("Bearer test"))
		log.assert_called_once_with("Error from Loganne: InvalidHeader sending contactUpdated event")

	def test_startup_refused_without_endpoint_or_key(self):
		for name in ["LOGANNE_ENDPOINT", "KEY_LUCOS_LOGANNE"]:
			for value in ["", " \n"]:
				result = subprocess.run(
					[sys.executable, "-c", "import settings"],
					cwd=settings.PROJECT_PATH,
					env={**os.environ, name: value},
					capture_output=True,
					text=True,
				)
				self.assertNotEqual(result.returncode, 0)
				self.assertIn(name + " environment variable not set", result.stderr)
