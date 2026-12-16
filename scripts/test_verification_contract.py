"""Contract synchronization is stricter than the verification scope classifier."""

import copy
import json
import unittest

from verification_contract import additive_contract, check_contract


class ContractCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.source = {
            "path": "src/contracts/openapi.json",
            "apiVersion": "1",
            "ref": "same-commit",
        }
        self.consumer = {
            "openapi": "3.1.0",
            "info": {"title": "app", "version": "1"},
            "security": [{"Bearer": []}],
            "paths": {"/old": {"get": {"responses": {"200": {"description": "ok"}}}}},
            "components": {
                "schemas": {
                    "Old": {"type": "object", "properties": {"id": {"type": "integer"}}}
                },
                "securitySchemes": {"Bearer": {"type": "http", "scheme": "bearer"}},
            },
        }

    def test_new_path_method_and_unreferenced_components_are_additive(self):
        provider = copy.deepcopy(self.consumer)
        provider["paths"]["/new"] = {
            "get": {"responses": {"200": {"description": "new"}}}
        }
        provider["paths"]["/old"]["post"] = {
            "responses": {"201": {"description": "created"}}
        }
        provider["components"]["schemas"]["New"] = {"type": "string"}
        self.assertTrue(additive_contract(self.consumer, provider))
        self.assertTrue(additive_contract(self.consumer, self.consumer))
        with self.assertRaisesRegex(ValueError, "contract-sync"):
            check_contract(provider, self.consumer, self.source)

    def test_only_formatting_and_object_key_order_may_differ(self):
        provider = json.loads(json.dumps(self.consumer, sort_keys=True, indent=2))
        check_contract(provider, self.consumer, self.source)
        for fragment in ("paths", "components"):
            changed = copy.deepcopy(provider)
            changed[fragment]["extra"] = {}
            for left, right in ((changed, provider), (provider, changed)):
                with self.subTest(fragment=fragment), self.assertRaises(ValueError):
                    check_contract(left, right, self.source)

    def test_source_follows_the_same_repository_and_version(self):
        for field in ("path", "apiVersion", "ref"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "source.json"):
                check_contract(self.consumer, self.consumer, {**self.source, field: "stale"})

    def test_changed_or_removed_existing_guarantees_are_rejected(self):
        self.consumer["components"]["schemas"]["BooleanConst"] = {"const": True}
        mutations = [
            lambda p: p["components"]["schemas"]["BooleanConst"].update(const=1),
            lambda p: p["paths"].pop("/old"),
            lambda p: p["paths"]["/old"]["get"]["responses"].pop("200"),
            lambda p: p["paths"]["/old"].update(
                parameters=[{"name": "required", "in": "query", "required": True}]
            ),
            lambda p: p["components"]["schemas"]["Old"].update(required=["id"]),
            lambda p: p["components"]["schemas"]["Old"]["properties"]["id"].update(
                type="string"
            ),
            lambda p: p.update(security=[]),
            lambda p: p.update(servers=[{"url": "https://other.example"}]),
        ]
        for mutate in mutations:
            provider = copy.deepcopy(self.consumer)
            mutate(provider)
            self.assertFalse(additive_contract(self.consumer, provider))
            with self.assertRaises(ValueError):
                check_contract(provider, self.consumer, self.source)
        self.assertFalse(additive_contract({}, []))
