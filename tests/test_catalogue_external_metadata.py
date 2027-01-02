"""Synthetic external-source projection against the native CKAN harness."""

from __future__ import annotations

import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock, patch

import catalogue_ckan as portal
import catalogue_external_metadata as ext
import catalogue_publication as pub
from test_catalogue_ckan import actions, project, published

AT = datetime(2027, 1, 2, tzinfo=UTC)


def source(**changes):
    return {
        "source_id": "external:example:synthetic-vocabulary",
        "title": "Invented vocabulary",
        "authority": "Example authority",
        "edition": "1.0",
        "source_url": "https://example.invalid/vocabulary",
        "license_url": "https://example.invalid/terms",
        "access": "licence_required",
        **changes,
    }


def approval(row, expiry=AT + timedelta(days=1)):
    return {
        row["source_id"]: {
            "metadata_sha256": ext.metadata_digest(row),
            "expires_at": expiry.isoformat(),
        }
    }


class ExternalMetadata(unittest.TestCase):
    def test_integrated_canary_preserves_native_projection(self):
        row = source()
        (card,) = ext.cards([row], approval(row), at=AT)
        combined = pub.project(
            {"hub": {}, "github": {}},
            [],
            [],
            {},
            [],
            set(),
            external_metadata=([row], approval(row), AT),
        )
        self.assertEqual(combined, [card])
        self.assertEqual(card["resources"], [])
        self.assertEqual(card["url"], row["source_url"])
        self.assertEqual(card["license_id"], "notspecified")
        self.assertIn("Discovery only", card["notes"])
        self.assertEqual(project()[0]["name"], "hf-example")
        revised = source(edition="2.0")
        (new,) = ext.cards([revised], approval(revised), at=AT)
        self.assertEqual(new["name"], card["name"])
        self.assertNotEqual(new["version"], card["version"])

    def test_missing_drift_and_expiry_fail_closed(self):
        row = source()
        for decisions in (
            {},
            approval(row, AT),
            approval(row, AT - timedelta(days=1)),
            approval(source(edition="other")),
        ):
            self.assertEqual(ext.cards([row], decisions, at=AT), [])
        self.assertRaises(ValueError, ext.cards, [row, row], approval(row), at=AT)
        self.assertRaises(ValueError, ext.cards, [row], approval(row), at=AT.replace(tzinfo=None))

    def test_non_metadata_fields_and_nonpublic_url_shapes_rejected(self):
        for change in (
            {"payload": "not permitted"},
            {"access": "download"},
            {"source_url": "file:///private/data"},
            {"source_url": "https://example.invalid/terms?token=secret"},
            {"source_url": "https://user@example.invalid/terms"},
            {"source_url": "https://127.0.0.1/terms"},
            {"source_url": "https://internal.example.local/terms"},
            {"source_url": "https://example.invalid/a/../terms"},
            {"source_url": "https://example.invalid/a%2fb"},
        ):
            row = source(**change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                ext.cards([row], approval(row), at=AT)

    def test_native_adapter_downgrade_replay_and_expiry(self):
        row = source()
        (card,) = ext.cards([row], approval(row), at=AT)
        previous = published(
            {
                **card,
                "resources": [
                    {
                        "name": "synthetic old download",
                        "url": "https://example.invalid/download",
                        "format": "HTML",
                        "description": "old synthetic fixture",
                    }
                ],
            }
        )
        write = Mock()
        count = actions.reconcile(write, "org", [card], {card["name"]: previous})
        self.assertEqual(count["updated"], 1)
        args, fields = write.call_args
        self.assertEqual(args, ("package_update",))
        self.assertEqual(fields["id"], previous["id"])
        self.assertEqual(fields["name"], previous["name"])
        self.assertEqual(fields["resources"], [])
        current = published(card)

        def read(operation, **query):
            return {
                "package_list": [card["name"]],
                "package_search": {"count": 1, "results": [current]},
                "package_show": current,
            }[operation]

        with patch.object(portal, "action", side_effect=read):
            self.assertEqual(portal.verify([card])["resources"], 0)
        self.assertEqual(actions.readback(read, [card], "org"), {card["name"]: current})
        write.reset_mock()
        replay = actions.reconcile(write, "org", [card], {card["name"]: current})
        self.assertEqual(replay["unchanged"], 1)
        write.assert_not_called()
        expired = ext.cards([row], approval(row, AT), at=AT)
        self.assertEqual(
            actions.reconcile(write, "org", expired, {card["name"]: current})["withdrawn"],
            1,
        )
        write.assert_called_once_with("package_patch", id=current["id"], private=True)
        with (
            patch.object(portal, "action", side_effect=read),
            self.assertRaises(ValueError),
        ):
            portal.verify(expired)


if __name__ == "__main__":
    unittest.main()
