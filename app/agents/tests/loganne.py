from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from agents import loganne as events


@patch.object(events, "BASE_URL", "https://contacts.test")
@patch.object(events, "serializePerson", return_value={"id": 1})
class LoganneEventTest(SimpleTestCase):
	"""Checks the whole body of each event this system sends, as other systems read them."""

	def setUp(self):
		self.agent = MagicMock(eolas_uri="https://eolas.test/new")
		self.agent.getName.return_value = "Sam"
		self.agent.get_absolute_url.return_value = "/people/1"

	def assertSends(self, send, expected):
		with patch("loganne.session.post") as post:
			send()
		post.assert_called_once()
		self.assertEqual(post.call_args.kwargs["json"], {"source": "lucos_contacts", "level": "routine", **expected})

	def test_agent_actions(self, serialize):
		for send, action in [(events.contactCreated, "created"), (events.contactUpdated, "updated")]:
			self.assertSends(lambda: send(self.agent), {
				"type": "contact" + action.title(),
				"humanReadable": 'Contact "Sam" ' + action,
				"agent": {"id": 1},
				"url": "https://contacts.test/people/1",
			})

	def test_star_changed(self, serialize):
		for starred, action in [(True, "starred"), (False, "unstarred")]:
			self.agent.starred = starred
			self.assertSends(lambda: events.contactStarChanged(self.agent), {
				"type": "contact" + action.title(),
				"humanReadable": 'Contact "Sam" ' + action,
				"agent": {"id": 1},
				"url": "https://contacts.test/people/1",
			})

	def test_deleted(self, serialize):
		self.assertSends(lambda: events.contactDeleted("Sam", 1, "/people/1"), {
			"type": "contactDeleted",
			"humanReadable": 'Contact "Sam" deleted',
			"agent": {"id": 1, "name": "Sam"},
			"url": "https://contacts.test/people/1",
		})

	def test_linked(self, serialize):
		self.assertSends(lambda: events.contactLinked(self.agent, None), {
			"type": "contactLinked",
			"humanReadable": 'Linked contact "Sam" to eolas entity https://eolas.test/new',
			"url": "https://contacts.test/people/1",
			"contactUri": "https://contacts.test/people/1",
			"eolasUri": "https://eolas.test/new",
			"previousEolasUri": None,
		})

	def test_unlinked(self, serialize):
		self.assertSends(lambda: events.contactUnlinked(self.agent, "https://eolas.test/old"), {
			"type": "contactUnlinked",
			"humanReadable": 'Unlinked contact "Sam" from eolas entity https://eolas.test/old',
			"url": "https://contacts.test/people/1",
			"contactUri": "https://contacts.test/people/1",
			"previousEolasUri": "https://eolas.test/old",
		})

	def test_relationship_deleted(self, serialize):
		self.assertSends(lambda: events.relationshipDeleted("Sam", "Alex", "parent"), {
			"type": "relationshipDeleted",
			"humanReadable": 'Relationship "parent" between "Sam" and "Alex" deleted',
		})
