"""B1 — connection, conversation and inbound schema.

Done when verified — the migration enforces unique channel/account/provider
ID and the same contact on different channels remains separate.
"""
from django.db import IntegrityError, transaction
from django.test import TestCase

from messaging.models import Channel, Contact, Conversation, InboundMessage
from messaging.tests.factories import make_account, make_inbound, make_owner


class SchemaTests(TestCase):
    def setUp(self):
        self.owner = make_owner()
        self.gmail = make_account(self.owner, Channel.GMAIL, "demo-mail")
        self.whatsapp = make_account(self.owner, Channel.WHATSAPP, "demo-chat")

    def test_provider_message_id_unique_per_channel_and_account(self):
        make_inbound(self.gmail)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                InboundMessage.objects.create(
                    channel=self.gmail.channel,
                    account=self.gmail,
                    conversation=self.gmail.conversations.get(),
                    sender=self.gmail.contacts.get(),
                    provider_message_id="mail-1",
                    received_at="2026-12-21T04:00:00Z",
                    text="duplicate",
                )

    def test_same_provider_message_id_reused_on_other_channel_is_new_row(self):
        gmail_inbound = make_inbound(self.gmail, provider_message_id="mail-42")
        chat_inbound = make_inbound(
            self.whatsapp,
            conversation_id="chat-7",
            provider_message_id="mail-42",
        )
        self.assertNotEqual(gmail_inbound.pk, chat_inbound.pk)
        self.assertEqual(InboundMessage.objects.count(), 2)

    def test_same_sender_on_two_channels_stays_two_contacts(self):
        make_inbound(self.gmail, sender_id="student-1")
        make_inbound(
            self.whatsapp, conversation_id="chat-7", sender_id="student-1"
        )
        contacts = Contact.objects.filter(sender_ref="student-1")
        self.assertEqual(contacts.count(), 2)
        self.assertEqual(
            {contact.account_id for contact in contacts},
            {self.gmail.pk, self.whatsapp.pk},
        )

    def test_conversation_is_scoped_to_the_channel_account(self):
        make_inbound(self.gmail, conversation_id="thread-7")
        make_inbound(self.whatsapp, conversation_id="thread-7")
        self.assertEqual(Conversation.objects.filter(provider_conversation_id="thread-7").count(), 2)

    def test_inbound_stores_text_flags_and_recipients(self):
        inbound = make_inbound(
            self.gmail,
            recipient_ids=["demo-mail"],
            flags=["attachment"],
        )
        self.assertEqual(inbound.channel, "gmail")
        self.assertEqual(inbound.recipient_refs, ["demo-mail"])
        self.assertEqual(inbound.flags, ["attachment"])
        self.assertEqual(inbound.text, "What file type should I submit?")
