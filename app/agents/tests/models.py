# -*- coding: utf-8 -*-

from django.db import IntegrityError, transaction
from django.test import TestCase
from agents.models import Person, Relationship, EmailAddress
from agents.models.relationshipTypes import Parent, Child, Sibling

def get_agents_by_relType(subject, relType):
	return [rel.object for rel in Relationship.objects.filter(subject=subject, relationshipType=relType)]

class RelationshipTest(TestCase):

	def test_symmetrical_transitive_relationship(self):
		luke = Person.objects.create()
		rowan = Person.objects.create()
		roise = Person.objects.create()
		Relationship.objects.create(subject=luke, object=rowan, relationshipType='sibling')
		Relationship.objects.create(subject=rowan, object=roise, relationshipType='sibling')

		self.assertEqual(get_agents_by_relType(luke, 'sibling'), [rowan, roise])
		self.assertEqual(get_agents_by_relType(rowan, 'sibling'), [luke, roise])
		self.assertEqual(get_agents_by_relType(roise, 'sibling'), [luke, rowan])

	def test_symmetrical_relationship(self):
		luke = Person.objects.create()
		james = Person.objects.create()
		roise = Person.objects.create()
		Relationship.objects.create(subject=luke, object=james, relationshipType='half-sibling')
		Relationship.objects.create(subject=james, object=roise, relationshipType='half-sibling')

		self.assertEqual(get_agents_by_relType(luke, 'half-sibling'), [james])
		self.assertEqual(get_agents_by_relType(james, 'half-sibling'), [luke, roise])
		self.assertEqual(get_agents_by_relType(roise, 'half-sibling'), [james])

	def test_inverse_relationship(self):
		luke = Person.objects.create()
		rachel = Person.objects.create()
		Relationship.objects.create(subject=luke, object=rachel, relationshipType='aunt/uncle')

		self.assertEqual(get_agents_by_relType(luke, 'aunt/uncle'), [rachel])
		self.assertEqual(get_agents_by_relType(luke, 'nibling'), [])
		self.assertEqual(get_agents_by_relType(rachel, 'aunt/uncle'), [])
		self.assertEqual(get_agents_by_relType(rachel, 'nibling'), [luke])

	def test_inferred_relationship_subject_rel_first(self):
		luke = Person.objects.create()
		mark = Person.objects.create()
		rachel = Person.objects.create()
		Relationship.objects.create(subject=luke, object=mark, relationshipType='parent')
		Relationship.objects.create(subject=mark, object=rachel, relationshipType='sibling')

		self.assertEqual(get_agents_by_relType(luke, 'aunt/uncle'), [rachel])
		self.assertEqual(get_agents_by_relType(mark, 'aunt/uncle'), [])
		self.assertEqual(get_agents_by_relType(rachel, 'aunt/uncle'), [])

	def test_inferred_relationship_object_rel_first(self):
		luke = Person.objects.create()
		mark = Person.objects.create()
		rachel = Person.objects.create()
		Relationship.objects.create(subject=mark, object=rachel, relationshipType='sibling')
		Relationship.objects.create(subject=luke, object=mark, relationshipType='parent')

		self.assertEqual(get_agents_by_relType(luke, 'aunt/uncle'), [rachel])
		self.assertEqual(get_agents_by_relType(mark, 'aunt/uncle'), [])
		self.assertEqual(get_agents_by_relType(rachel, 'aunt/uncle'), [])

	def test_complicated_relationship_inference(self):
		luke = Person.objects.create()
		ruth = Person.objects.create()
		felim = Person.objects.create()
		myra = Person.objects.create()
		brenda = Person.objects.create()
		frances = Person.objects.create()

		Relationship.objects.create(subject=luke, object=ruth, relationshipType='parent')
		Relationship.objects.create(subject=ruth, object=felim, relationshipType='sibling')
		Relationship.objects.create(subject=myra, object=felim, relationshipType='sibling')
		Relationship.objects.create(subject=brenda, object=myra, relationshipType='child')
		Relationship.objects.create(subject=frances, object=brenda, relationshipType='sibling')

		self.assertEqual(get_agents_by_relType(luke, 'aunt/uncle'), [felim, myra])
		self.assertCountEqual(get_agents_by_relType(frances, 'nibling'), [myra, ruth, felim])
		self.assertEqual(get_agents_by_relType(luke, 'great aunt/uncle'), [frances])

	def test_prevent_duplicate_relationships(self):
		from django.db import IntegrityError, transaction
		luke = Person.objects.create()
		rowan = Person.objects.create()
		Relationship.objects.create(subject=luke, object=rowan, relationshipType='sibling')
		with self.assertRaises(IntegrityError):
			with transaction.atomic():
				Relationship.objects.create(subject=luke, object=rowan, relationshipType='sibling')
		
		relationships = Relationship.objects.filter(subject=luke, object=rowan, relationshipType='sibling')
		self.assertEqual(relationships.count(), 1)

	def test_merge_removes_duplicate_relationships(self):
		luke = Person.objects.create()
		rowan = Person.objects.create()
		third_person = Person.objects.create()
		Relationship.objects.create(subject=luke, object=third_person, relationshipType='sibling')
		Relationship.objects.create(subject=rowan, object=third_person, relationshipType='sibling')

		from agents.admin import PersonAdmin
		from django.contrib.admin.sites import AdminSite
		from django.test import RequestFactory

		admin = PersonAdmin(Person, AdminSite())
		request = RequestFactory().get('/')
		admin.merge(request, Person.objects.filter(id__in=[luke.id, rowan.id]))

		relationships = Relationship.objects.filter(subject=luke, object=third_person, relationshipType='sibling')
		self.assertEqual(relationships.count(), 1)

	def test_merge_two_agents_transfers_relationships(self):
		"""_merge_two_agents moves secondary's relationships to mainagent and deletes secondary."""
		from agents.admin import PersonAdmin
		from django.contrib.admin.sites import AdminSite

		main_person = Person.objects.create()
		secondary_person = Person.objects.create()
		third_person = Person.objects.create()
		Relationship.objects.create(subject=secondary_person, object=third_person, relationshipType='sibling')

		admin_instance = PersonAdmin(Person, AdminSite())
		admin_instance._merge_two_agents(main_person, secondary_person)

		# secondary should be deleted
		self.assertFalse(Person.objects.filter(pk=secondary_person.pk).exists())
		# main should now have the relationship
		self.assertEqual(
			Relationship.objects.filter(subject=main_person, object=third_person, relationshipType='sibling').count(),
			1,
		)

	def test_merge_two_agents_removes_duplicate_relationships(self):
		"""_merge_two_agents drops duplicate relationships rather than violating the unique constraint."""
		from agents.admin import PersonAdmin
		from django.contrib.admin.sites import AdminSite

		main_person = Person.objects.create()
		secondary_person = Person.objects.create()
		third_person = Person.objects.create()
		Relationship.objects.create(subject=main_person, object=third_person, relationshipType='sibling')
		Relationship.objects.create(subject=secondary_person, object=third_person, relationshipType='sibling')

		admin_instance = PersonAdmin(Person, AdminSite())
		admin_instance._merge_two_agents(main_person, secondary_person)

		self.assertFalse(Person.objects.filter(pk=secondary_person.pk).exists())
		self.assertEqual(
			Relationship.objects.filter(subject=main_person, object=third_person, relationshipType='sibling').count(),
			1,
		)

	def test_merge_two_agents_main_person_survives(self):
		"""The main person always survives; the secondary is deleted."""
		from agents.admin import PersonAdmin
		from django.contrib.admin.sites import AdminSite

		main_person = Person.objects.create()
		secondary_person = Person.objects.create()
		main_id = main_person.pk

		admin_instance = PersonAdmin(Person, AdminSite())
		admin_instance._merge_two_agents(main_person, secondary_person)

		self.assertTrue(Person.objects.filter(pk=main_id).exists())
		self.assertFalse(Person.objects.filter(pk=secondary_person.pk).exists())

	def test_merge_two_agents_both_have_primary_email(self):
		"""Merging two people who each already have their own primary email must not
		trip the partial-unique constraint - and mainagent's existing primary wins."""
		from agents.admin import PersonAdmin
		from django.contrib.admin.sites import AdminSite

		main_person = Person.objects.create()
		secondary_person = Person.objects.create()
		main_email = EmailAddress.objects.create(agent=main_person, address='main@example.com')
		secondary_email = EmailAddress.objects.create(agent=secondary_person, address='secondary@example.com')
		self.assertTrue(main_email.is_primary)
		self.assertTrue(secondary_email.is_primary)

		admin_instance = PersonAdmin(Person, AdminSite())
		admin_instance._merge_two_agents(main_person, secondary_person)

		emails = EmailAddress.objects.filter(agent=main_person)
		self.assertEqual(emails.count(), 2)
		primaries = emails.filter(is_primary=True)
		self.assertEqual(primaries.count(), 1)
		self.assertEqual(primaries.first().address, 'main@example.com')

	def test_merge_two_agents_only_secondary_has_primary_email(self):
		"""If mainagent has no primary email of its own, the merged-in address
		(secondary's former primary) is auto-designated primary - same auto-first
		behaviour as adding a person's first active email."""
		from agents.admin import PersonAdmin
		from django.contrib.admin.sites import AdminSite

		main_person = Person.objects.create()
		secondary_person = Person.objects.create()
		secondary_email = EmailAddress.objects.create(agent=secondary_person, address='secondary@example.com')
		self.assertTrue(secondary_email.is_primary)

		admin_instance = PersonAdmin(Person, AdminSite())
		admin_instance._merge_two_agents(main_person, secondary_person)

		primaries = EmailAddress.objects.filter(agent=main_person, is_primary=True)
		self.assertEqual(primaries.count(), 1)
		self.assertEqual(primaries.first().address, 'secondary@example.com')

class CousinRelationshipTest(TestCase):

	def test_cousin_of_person_without_parents_links_back(self):
		orphan = Person.objects.create()
		aunt = Person.objects.create()
		cousin = Person.objects.create()
		Relationship.objects.create(subject=orphan, object=aunt, relationshipType='aunt/uncle')
		Relationship.objects.create(subject=aunt, object=cousin, relationshipType='child')

		self.assertEqual(get_agents_by_relType(orphan, 'first cousin'), [cousin])
		self.assertEqual(get_agents_by_relType(cousin, 'first cousin'), [orphan])

	def test_deleting_cousin_removes_both_directions(self):
		luke = Person.objects.create()
		james = Person.objects.create()
		relationship = Relationship.objects.create(subject=luke, object=james, relationshipType='first cousin')
		self.assertEqual(get_agents_by_relType(james, 'first cousin'), [luke])

		plan = relationship.delete()
		self.assertEqual(plan.kind, 'safe')
		Relationship._perform_staged_deletion(plan.staged)

		self.assertFalse(Relationship.objects.exists())

class RelationshipTypeTest(TestCase):

	def test_parent_relationship(self):
		parent = Parent()
		self.assertEqual(parent.inverse, Child)

	def test_child_relationship(self):
		child = Child()
		self.assertEqual(child.inverse, Parent)

	def test_sibling_relationships(self):
		sibling = Sibling()
		self.assertEqual(sibling.inverse, Sibling)

class DeathTest(TestCase):
	def test_death_date_sets_is_dead(self):
		jacqui = Person.objects.create()
		jacqui.year_of_death = 2021
		jacqui.save()
		self.assertTrue(jacqui.is_dead)
	def test_is_dead_stays_without_death_date(self):
		jim = Person.objects.create()
		jim.is_dead = True
		jim.save()
		self.assertTrue(jim.is_dead)
	def test_staying_alive(self):
		luke = Person.objects.create()
		luke.is_dead =False
		self.assertFalse(luke.is_dead)

class EmailAddressPrimaryTest(TestCase):

	def test_first_active_email_is_auto_primary(self):
		luke = Person.objects.create()
		email = EmailAddress.objects.create(agent=luke, address='luke@example.com')
		self.assertTrue(email.is_primary)

	def test_second_email_is_not_auto_primary(self):
		luke = Person.objects.create()
		first = EmailAddress.objects.create(agent=luke, address='first@example.com')
		second = EmailAddress.objects.create(agent=luke, address='second@example.com')
		self.assertTrue(first.is_primary)
		self.assertFalse(second.is_primary)

	def test_setting_new_primary_unsets_old_one(self):
		luke = Person.objects.create()
		first = EmailAddress.objects.create(agent=luke, address='first@example.com')
		second = EmailAddress.objects.create(agent=luke, address='second@example.com')

		second.is_primary = True
		second.save()
		first.refresh_from_db()

		self.assertFalse(first.is_primary)
		self.assertTrue(second.is_primary)

	def test_inactive_email_cannot_be_primary(self):
		luke = Person.objects.create()
		email = EmailAddress.objects.create(agent=luke, address='luke@example.com', active=False)
		self.assertFalse(email.is_primary)

	def test_deactivating_the_primary_clears_it(self):
		luke = Person.objects.create()
		email = EmailAddress.objects.create(agent=luke, address='luke@example.com')
		self.assertTrue(email.is_primary)

		email.active = False
		email.save()

		self.assertFalse(email.is_primary)

	def test_new_active_email_becomes_primary_after_old_primary_deactivated(self):
		luke = Person.objects.create()
		first = EmailAddress.objects.create(agent=luke, address='first@example.com')
		first.active = False
		first.save()

		second = EmailAddress.objects.create(agent=luke, address='second@example.com')
		self.assertTrue(second.is_primary)

	def test_person_can_have_no_primary_email(self):
		luke = Person.objects.create()
		self.assertFalse(EmailAddress.objects.filter(agent=luke, is_primary=True).exists())

	def test_db_constraint_prevents_two_primaries_for_same_person(self):
		luke = Person.objects.create()
		first = EmailAddress.objects.create(agent=luke, address='first@example.com')
		second = EmailAddress.objects.create(agent=luke, address='second@example.com')

		# Bypass the save() invariant directly to prove the DB-level backstop holds.
		with self.assertRaises(IntegrityError):
			with transaction.atomic():
				EmailAddress.objects.filter(pk=second.pk).update(is_primary=True)

	def test_different_people_can_each_have_their_own_primary(self):
		luke = Person.objects.create()
		james = Person.objects.create()
		lukes_email = EmailAddress.objects.create(agent=luke, address='luke@example.com')
		james_email = EmailAddress.objects.create(agent=james, address='james@example.com')
		self.assertTrue(lukes_email.is_primary)
		self.assertTrue(james_email.is_primary)
