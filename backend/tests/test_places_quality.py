import unittest
from unittest.mock import AsyncMock, patch
import httpx
from app.scrapers.google_places import parse_new_address_components, search_places


class PlacesQualityTests(unittest.IsolatedAsyncioTestCase):
    def test_authoritative_state_wins_over_postcode_guess(self):
        fields = [{"types": ["postal_code"], "longText": "12101"},
                  {"types": ["administrative_area_level_1"], "longText": "Berlin"}]
        self.assertEqual(parse_new_address_components(fields)[3], "Berlin")

    async def test_country_status_duplicates_and_repeated_token(self):
        def place(key, country="DE", status="OPERATIONAL"):
            return {"id": key, "displayName": {"text": key}, "businessStatus": status,
                    "addressComponents": [{"types": ["country"], "shortText": country}]}
        client = AsyncMock()
        client.post.return_value = httpx.Response(200, json={"places": [
            place("german"), place("german"), place("british", "GB"),
            place("unknown", ""), place("closed", status="CLOSED_PERMANENTLY")], "nextPageToken": "same"})
        context = AsyncMock()
        context.__aenter__.return_value = client
        with patch("app.scrapers.google_places.httpx.AsyncClient", return_value=context), patch("app.scrapers.google_places.asyncio.sleep", new_callable=AsyncMock):
            results = await search_places("Elektriker", api_key="synthetic-test-key")
        self.assertEqual([p.place_id for p in results], ["german"])
        self.assertEqual(client.post.await_count, 2)
        self.assertIn("pageSize", client.post.call_args.kwargs["json"])

    async def test_missing_key_does_not_call_provider(self):
        with patch("app.scrapers.google_places.settings.google_places_api_key", ""), patch("app.scrapers.google_places.httpx.AsyncClient") as client:
            result = await search_places("Elektriker")
            self.assertTrue(result[0].errors)
            client.assert_not_called()
