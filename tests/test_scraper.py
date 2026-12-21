import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime, timedelta
from telegram.error import BadRequest, Forbidden, NetworkError, RetryAfter, TimedOut

from hestia_utils.parser import Home


class TestScrapeSite:
    @patch('scraper.broadcast', new_callable=AsyncMock)
    @patch('scraper.db')
    @patch('scraper.requests')
    def test_new_homes_written_and_broadcast(self, mock_requests, mock_db, mock_broadcast):
        from scraper import scrape_site

        # Mock GET response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_requests.get.return_value = mock_response

        # Mock HomeResults to return one home
        test_home = Home(address="Kerkstraat 10", city="Amsterdam", url="http://test.com", agency="rebo", price=1500)
        with patch('scraper.HomeResults') as mock_hr:
            mock_hr.return_value = [test_home]

            # No previous homes in DB
            mock_db.fetch_all.side_effect = [
                [],  # previous homes query
            ]

            target = {
                "id": 1,
                "agency": "rebo",
                "queryurl": "http://api.test.com",
                "method": "GET",
                "headers": {},
                "post_data": None
            }

            import asyncio
            asyncio.get_event_loop().run_until_complete(scrape_site(target))

            mock_db.add_home.assert_called_once()
            mock_broadcast.assert_called_once()
            broadcast_homes = mock_broadcast.call_args[0][0]
            assert len(broadcast_homes) == 1
            assert broadcast_homes[0].address == "Kerkstraat 10"

    @patch('scraper.broadcast', new_callable=AsyncMock)
    @patch('scraper.db')
    @patch('scraper.requests')
    def test_logs_parsed_and_new_counts(self, mock_requests, mock_db, mock_broadcast):
        from scraper import scrape_site
        import asyncio

        mock_requests.get.return_value = MagicMock(status_code=200)
        mock_db.fetch_all.return_value = [{"address": "Kerkstraat 10", "city": "Amsterdam"}]
        homes = [
            Home(address="Kerkstraat 10", city="Amsterdam", url="http://test.com/1", agency="rebo", price=1500),
            Home(address="Kerkstraat 12", city="Amsterdam", url="http://test.com/2", agency="rebo", price=1500),
        ]
        target = {
            "id": 1, "agency": "rebo", "queryurl": "http://api.test.com",
            "method": "GET", "headers": {}, "post_data": None
        }

        with patch('scraper.HomeResults', return_value=homes), patch('scraper.logger') as mock_logger:
            asyncio.get_event_loop().run_until_complete(scrape_site(target))

        mock_logger.info.assert_called_once_with("[rebo (1)] Parsed 2 homes, 1 new")

    @patch('scraper.broadcast', new_callable=AsyncMock)
    @patch('scraper.db')
    @patch('scraper.requests')
    def test_non_200_raises_connection_error(self, mock_requests, mock_db, mock_broadcast):
        from scraper import scrape_site

        mock_response = MagicMock()
        mock_response.status_code = 403
        mock_requests.get.return_value = mock_response

        target = {
            "id": 1, "agency": "rebo", "queryurl": "http://api.test.com",
            "method": "GET", "headers": {}, "post_data": None
        }

        import asyncio
        with pytest.raises(ConnectionError, match="non-OK status code"):
            asyncio.get_event_loop().run_until_complete(scrape_site(target))

    @patch('scraper.broadcast', new_callable=AsyncMock)
    @patch('scraper.db')
    @patch('scraper.requests')
    def test_post_method(self, mock_requests, mock_db, mock_broadcast):
        from scraper import scrape_site

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_requests.post.return_value = mock_response

        with patch('scraper.HomeResults') as mock_hr:
            mock_hr.return_value = []
            mock_db.fetch_all.return_value = []

            target = {
                "id": 1, "agency": "rebo", "queryurl": "http://api.test.com",
                "method": "POST", "headers": {"Content-Type": "application/json"},
                "post_data": {"query": "test"}
            }

            import asyncio
            asyncio.get_event_loop().run_until_complete(scrape_site(target))

            mock_requests.post.assert_called_once_with(
                "http://api.test.com",
                json={"query": "test"},
                headers={"Content-Type": "application/json"}
            )

    @patch('scraper.broadcast', new_callable=AsyncMock)
    @patch('scraper.db')
    @patch('scraper.requests')
    def test_post_ndjson_method(self, mock_requests, mock_db, mock_broadcast):
        from scraper import scrape_site

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_requests.post.return_value = mock_response

        with patch('scraper.HomeResults') as mock_hr:
            mock_hr.return_value = []
            mock_db.fetch_all.return_value = []

            target = {
                "id": 1, "agency": "rebo", "queryurl": "http://api.test.com",
                "method": "POST_NDJSON", "headers": {},
                "post_data": [{"index": "test"}, {"query": "match_all"}]
            }

            import asyncio
            asyncio.get_event_loop().run_until_complete(scrape_site(target))

            call_args = mock_requests.post.call_args
            assert call_args[1]["data"].count("\n") == 2  # Two NDJSON lines

    @patch('scraper.broadcast', new_callable=AsyncMock)
    @patch('scraper.db')
    @patch('scraper.requests')
    def test_cachebust_placeholder_replaced(self, mock_requests, mock_db, mock_broadcast):
        from scraper import scrape_site

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_requests.get.return_value = mock_response

        with patch('scraper.HomeResults') as mock_hr:
            mock_hr.return_value = []
            mock_db.fetch_all.return_value = []

            target = {
                "id": 1, "agency": "rebo", "queryurl": "http://api.test.com/?a=1&_={cachebust}",
                "method": "GET", "headers": {}, "post_data": None
            }

            import asyncio
            asyncio.get_event_loop().run_until_complete(scrape_site(target))

            url = mock_requests.get.call_args[0][0]
            assert "{cachebust}" not in url
            assert url.split("_=")[1].isdigit()

    @patch('scraper.broadcast', new_callable=AsyncMock)
    @patch('scraper.db')
    @patch('scraper.requests')
    def test_unknown_method_raises(self, mock_requests, mock_db, mock_broadcast):
        from scraper import scrape_site

        target = {
            "id": 1, "agency": "test", "queryurl": "http://api.test.com",
            "method": "DELETE", "headers": {}, "post_data": None
        }

        import asyncio
        with pytest.raises(ValueError, match="Unknown method"):
            asyncio.get_event_loop().run_until_complete(scrape_site(target))

    @patch('scraper.broadcast', new_callable=AsyncMock)
    @patch('scraper.db')
    @patch('scraper.requests')
    def test_deduplication(self, mock_requests, mock_db, mock_broadcast):
        from scraper import scrape_site

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_requests.get.return_value = mock_response

        existing_home = Home(address="Kerkstraat 10", city="Amsterdam")
        new_home = Home(address="Kerkstraat 10", city="Amsterdam", url="http://test.com", agency="rebo", price=1500)
        brand_new = Home(address="Dorpsweg 5", city="Rotterdam", url="http://test.com/2", agency="rebo", price=1200)

        with patch('scraper.HomeResults') as mock_hr:
            mock_hr.return_value = [new_home, brand_new]
            mock_db.fetch_all.return_value = [
                {"address": "Kerkstraat 10", "city": "Amsterdam"}
            ]

            target = {
                "id": 1, "agency": "rebo", "queryurl": "http://api.test.com",
                "method": "GET", "headers": {}, "post_data": None
            }

            import asyncio
            asyncio.get_event_loop().run_until_complete(scrape_site(target))

            # Only brand_new should be added
            assert mock_db.add_home.call_count == 1
            call_args = mock_db.add_home.call_args[0]
            assert call_args[1] == "Dorpsweg 5"


class TestBroadcast:
    @pytest.mark.asyncio
    @patch('scraper.meta')
    @patch('scraper.db')
    async def test_applies_price_filter(self, mock_db, mock_meta):
        from scraper import broadcast

        mock_db.get_dev_mode.return_value = False
        mock_db.fetch_all.side_effect = [
            [{"telegram_id": 111, "telegram_enabled": True, "apns_token": None, "filter_min_price": 1000, "filter_max_price": 1500,
              "filter_cities": ["amsterdam"], "filter_agencies": ["rebo"], "filter_min_sqm": 0}],
            [{"agency": "rebo", "user_info": {"agency": "Rebo"}}]
        ]
        mock_meta.BOT.send_message = AsyncMock()

        home_in_range = Home(address="Straat 1", city="Amsterdam", url="http://a.com", agency="rebo", price=1200)
        home_too_expensive = Home(address="Straat 2", city="Amsterdam", url="http://b.com", agency="rebo", price=2000)

        await broadcast([home_in_range, home_too_expensive])

        assert mock_meta.BOT.send_message.call_count == 1

    @pytest.mark.asyncio
    @patch('scraper.meta')
    @patch('scraper.db')
    async def test_applies_city_filter(self, mock_db, mock_meta):
        from scraper import broadcast

        mock_db.get_dev_mode.return_value = False
        mock_db.fetch_all.side_effect = [
            [{"telegram_id": 111, "telegram_enabled": True, "apns_token": None, "filter_min_price": 0, "filter_max_price": 9999,
              "filter_cities": ["amsterdam"], "filter_agencies": ["rebo"], "filter_min_sqm": 0}],
            [{"agency": "rebo", "user_info": {"agency": "Rebo"}}]
        ]
        mock_meta.BOT.send_message = AsyncMock()

        home_right_city = Home(address="Straat 1", city="Amsterdam", url="http://a.com", agency="rebo", price=1200)
        home_wrong_city = Home(address="Straat 2", city="Rotterdam", url="http://b.com", agency="rebo", price=1200)

        await broadcast([home_right_city, home_wrong_city])

        assert mock_meta.BOT.send_message.call_count == 1

    @pytest.mark.asyncio
    @patch('scraper.meta')
    @patch('scraper.db')
    async def test_forbidden_disables_user(self, mock_db, mock_meta):
        from scraper import broadcast
        from telegram.error import Forbidden

        mock_db.get_dev_mode.return_value = False
        mock_db.fetch_all.side_effect = [
            [{"telegram_id": 111, "telegram_enabled": True, "apns_token": None, "filter_min_price": 0, "filter_max_price": 9999,
              "filter_cities": ["amsterdam"], "filter_agencies": ["rebo"], "filter_min_sqm": 0}],
            [{"agency": "rebo", "user_info": {"agency": "Rebo"}}]
        ]
        mock_meta.BOT.send_message = AsyncMock(side_effect=Forbidden("Forbidden: bot was blocked by the user"))

        home = Home(address="Straat 1", city="Amsterdam", url="http://a.com", agency="rebo", price=1200)

        await broadcast([home])

        mock_db.disable_user.assert_called_once_with(111)

    @pytest.mark.asyncio
    @patch('scraper.meta')
    @patch('scraper.db')
    async def test_applies_sqm_filter(self, mock_db, mock_meta):
        from scraper import broadcast

        mock_db.get_dev_mode.return_value = False
        mock_db.fetch_all.side_effect = [
            [{"telegram_id": 111, "telegram_enabled": True, "apns_token": None, "filter_min_price": 0, "filter_max_price": 9999,
              "filter_cities": ["amsterdam"], "filter_agencies": ["rebo"], "filter_min_sqm": 40}],
            [{"agency": "rebo", "user_info": {"agency": "Rebo"}}]
        ]
        mock_meta.BOT.send_message = AsyncMock()

        home_big = Home(address="Straat 1", city="Amsterdam", url="http://a.com", agency="rebo", price=1200, sqm=60)
        home_small = Home(address="Straat 2", city="Amsterdam", url="http://b.com", agency="rebo", price=1200, sqm=30)
        home_unknown = Home(address="Straat 3", city="Amsterdam", url="http://c.com", agency="rebo", price=1200, sqm=-1)

        await broadcast([home_big, home_small, home_unknown])

        # home_big (60 >= 40) and home_unknown (-1, passes) should be sent; home_small (30 < 40) filtered
        assert mock_meta.BOT.send_message.call_count == 2

    @pytest.mark.asyncio
    @patch("scraper.apns.build_home_notification_payload")
    @patch("scraper.apns.APNsClient")
    @patch("scraper.meta")
    @patch("scraper.db")
    async def test_sends_apns_for_matching_subscriber(
        self, mock_db, mock_meta, mock_apns_client_cls, mock_payload_builder
    ):
        from scraper import broadcast, SCRAPER_METRICS
        SCRAPER_METRICS.clear()

        mock_db.get_dev_mode.return_value = False
        mock_db.fetch_all.side_effect = [
            [
                {
                    "id": 1,
                    "device_id": "11111111-1111-1111-1111-111111111111",
                    "telegram_enabled": False,
                    "telegram_id": None,
                    "apns_token": "apns-token-1",
                    "filter_min_price": 0,
                    "filter_max_price": 9999,
                    "filter_cities": ["amsterdam"],
                    "filter_agencies": ["rebo"],
                    "filter_min_sqm": 0,
                }
            ],
            [{"agency": "rebo", "user_info": {"agency": "Rebo"}}],
        ]
        mock_meta.BOT.send_message = AsyncMock()

        client = MagicMock()
        client.enabled = True
        client.send.return_value = MagicMock(ok=True, should_retry=False, permanent_invalid=False, reason="", status_code=200)
        mock_apns_client_cls.return_value = client
        mock_payload_builder.return_value = {"aps": {"alert": {"title": "x", "body": "y"}}}

        home = Home(address="Straat 1", city="Amsterdam", url="http://a.com", agency="rebo", price=1200)
        await broadcast([home])

        mock_meta.BOT.send_message.assert_not_called()
        client.send.assert_called_once()
        mock_db.clear_apns_token.assert_not_called()
        assert SCRAPER_METRICS["apns:success"] == 1
        assert SCRAPER_METRICS["apns:failure"] == 0

    @pytest.mark.asyncio
    @patch("scraper.sleep")
    @patch("scraper.apns.build_home_notification_payload")
    @patch("scraper.apns.APNsClient")
    @patch("scraper.meta")
    @patch("scraper.db")
    async def test_apns_retries_transient_errors(
        self, mock_db, mock_meta, mock_apns_client_cls, mock_payload_builder, mock_sleep
    ):
        from scraper import broadcast, SCRAPER_METRICS
        SCRAPER_METRICS.clear()

        mock_db.get_dev_mode.return_value = False
        mock_db.fetch_all.side_effect = [
            [
                {
                    "id": 2,
                    "device_id": "22222222-2222-2222-2222-222222222222",
                    "telegram_enabled": False,
                    "telegram_id": None,
                    "apns_token": "apns-token-2",
                    "filter_min_price": 0,
                    "filter_max_price": 9999,
                    "filter_cities": ["amsterdam"],
                    "filter_agencies": ["rebo"],
                    "filter_min_sqm": 0,
                }
            ],
            [{"agency": "rebo", "user_info": {"agency": "Rebo"}}],
        ]
        mock_meta.BOT.send_message = AsyncMock()

        client = MagicMock()
        client.enabled = True
        retry_result = MagicMock(ok=False, should_retry=True, permanent_invalid=False, reason="TooManyRequests", status_code=429)
        success_result = MagicMock(ok=True, should_retry=False, permanent_invalid=False, reason="", status_code=200)
        client.send.side_effect = [retry_result, success_result]
        mock_apns_client_cls.return_value = client
        mock_payload_builder.return_value = {"aps": {"alert": {"title": "x", "body": "y"}}}

        home = Home(address="Straat 1", city="Amsterdam", url="http://a.com", agency="rebo", price=1200)
        await broadcast([home])

        assert client.send.call_count == 2
        mock_sleep.assert_called_once()
        mock_db.clear_apns_token.assert_not_called()
        assert SCRAPER_METRICS["apns:success"] == 1
        assert SCRAPER_METRICS["apns:failure"] == 0

    @pytest.mark.asyncio
    @patch("scraper.apns.build_home_notification_payload")
    @patch("scraper.apns.APNsClient")
    @patch("scraper.meta")
    @patch("scraper.db")
    async def test_apns_invalid_token_is_cleared(
        self, mock_db, mock_meta, mock_apns_client_cls, mock_payload_builder
    ):
        from scraper import broadcast, SCRAPER_METRICS
        SCRAPER_METRICS.clear()

        mock_db.get_dev_mode.return_value = False
        mock_db.fetch_all.side_effect = [
            [
                {
                    "id": 3,
                    "device_id": "33333333-3333-3333-3333-333333333333",
                    "telegram_enabled": False,
                    "telegram_id": None,
                    "apns_token": "invalid-token",
                    "filter_min_price": 0,
                    "filter_max_price": 9999,
                    "filter_cities": ["amsterdam"],
                    "filter_agencies": ["rebo"],
                    "filter_min_sqm": 0,
                }
            ],
            [{"agency": "rebo", "user_info": {"agency": "Rebo"}}],
        ]
        mock_meta.BOT.send_message = AsyncMock()

        client = MagicMock()
        client.enabled = True
        invalid_result = MagicMock(
            ok=False,
            should_retry=False,
            permanent_invalid=True,
            reason="Unregistered",
            status_code=410,
        )
        client.send.return_value = invalid_result
        mock_apns_client_cls.return_value = client
        mock_payload_builder.return_value = {"aps": {"alert": {"title": "x", "body": "y"}}}

        home = Home(address="Straat 1", city="Amsterdam", url="http://a.com", agency="rebo", price=1200)
        await broadcast([home])

        mock_db.clear_apns_token.assert_called_once_with(3)
        assert SCRAPER_METRICS["apns:success"] == 0
        assert SCRAPER_METRICS["apns:failure"] == 1


class TestSendTelegramMessage:
    @pytest.fixture(autouse=True)
    def setup_mocks(self):
        with patch("scraper.meta") as mock_meta, patch("scraper.sleep") as mock_sleep, \
                patch("scraper._last_telegram_send", float("-inf")):
            self.send = mock_meta.BOT.send_message = AsyncMock()
            self.sleep = mock_sleep
            yield

    def waits(self):
        """The waits before a retry, without the short ones between messages."""
        return [call.args[0] for call in self.sleep.call_args_list if call.args[0] > 1]

    @pytest.mark.asyncio
    async def test_sends_once_on_success(self):
        from scraper import _send_telegram_message

        await _send_telegram_message("111", "hi", disable_web_page_preview=True)

        self.send.assert_awaited_once_with(
            text="hi", chat_id="111", parse_mode="MarkdownV2", read_timeout=20, disable_web_page_preview=True
        )
        assert self.waits() == []

    @pytest.mark.asyncio
    async def test_waits_between_messages(self):
        from scraper import _send_telegram_message

        with patch("scraper.monotonic", side_effect=[100.0, 100.0, 100.01, 100.04, 105.0, 105.0]):
            for _ in range(3):
                await _send_telegram_message("111", "hi")

        waits = [call.args[0] for call in self.sleep.call_args_list]
        assert waits == pytest.approx([0, 0.03, 0])

    @pytest.mark.asyncio
    @pytest.mark.parametrize("retry_after", [5, timedelta(seconds=5)])
    async def test_rate_limit_waits_and_retries(self, retry_after):
        from scraper import _send_telegram_message

        error = RetryAfter(5)
        with patch.object(RetryAfter, "retry_after", retry_after, create=True):
            self.send.side_effect = [error, None]
            await _send_telegram_message("111", "hi")

        assert self.send.await_count == 2
        assert len(self.waits()) == 1
        assert 6 <= self.waits()[0] <= 7

    @pytest.mark.asyncio
    async def test_rate_limit_gives_up_after_five_retries(self):
        from scraper import _send_telegram_message

        self.send.side_effect = RetryAfter(5)
        with pytest.raises(RetryAfter):
            await _send_telegram_message("111", "hi")

        assert self.send.await_count == 6

    @pytest.mark.asyncio
    async def test_bad_gateway_retries_twice(self):
        from scraper import _send_telegram_message

        self.send.side_effect = NetworkError("Bad Gateway")
        with pytest.raises(NetworkError):
            await _send_telegram_message("111", "hi")

        assert self.send.await_count == 3
        assert self.waits() == [2, 5]

    @pytest.mark.asyncio
    @pytest.mark.parametrize("error", [
        TimedOut(),
        NetworkError("httpx.ReadError: "),
        BadRequest("Chat not found"),
        Forbidden("Forbidden: bot was blocked by the user"),
    ])
    async def test_other_errors_are_not_retried(self, error):
        from scraper import _send_telegram_message

        self.send.side_effect = error
        with pytest.raises(type(error)):
            await _send_telegram_message("111", "hi")

        assert self.send.await_count == 1

    @pytest.mark.asyncio
    @patch("scraper.db")
    async def test_broadcast_continues_with_next_user(self, mock_db):
        from scraper import broadcast

        sub = {"telegram_enabled": True, "apns_token": None, "filter_min_price": 0, "filter_max_price": 9999,
               "filter_cities": ["amsterdam"], "filter_agencies": ["rebo"], "filter_min_sqm": 0}
        mock_db.get_dev_mode.return_value = False
        mock_db.fetch_all.return_value = [{**sub, "telegram_id": str(i)} for i in (111, 222, 333)]
        self.send.side_effect = [RetryAfter(5), None, TimedOut(), None]

        with patch("scraper._get_agency_pretty_name", return_value="Rebo"), \
                patch("scraper.meta.escape_markdownv2", side_effect=lambda text: text), \
                patch("scraper.meta.escape_markdownv2_url", side_effect=lambda url: url):
            await broadcast([Home(address="Straat 1", city="Amsterdam", url="http://a.com", agency="rebo", price=1200)])

        assert [call.kwargs["chat_id"] for call in self.send.await_args_list] == ["111", "111", "222", "333"]
        mock_db.disable_user.assert_not_called()
