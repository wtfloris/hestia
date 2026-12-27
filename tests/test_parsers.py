import json
import pytest
from hestia_utils.parser import Home, HomeResults


class TestHomeResultsUnknownSource:
    def test_unknown_source_raises(self, mock_response):
        r = mock_response({"data": []})
        with pytest.raises(ValueError, match="Unknown source"):
            HomeResults("nonexistent_agency", r)


class TestHomeResultsIndexing:
    def test_getitem(self, mock_response):
        data = {"data": [rebo_listing(street="Straat", house_number="1", city="Amsterdam")]}
        r = mock_response(data)
        results = HomeResults("rebo", r)
        assert results[0].address == "Straat 1"


class TestParseVesteda:
    def test_basic_parsing(self, mock_response):
        data = {"results": {"objects": [
            {
                "status": 1, "onlySixtyFivePlus": False,
                "street": "Kerkstraat", "houseNumber": "10", "houseNumberAddition": None,
                "city": "Amsterdam", "url": "/huurwoning/amsterdam/kerkstraat-10",
                "priceUnformatted": 1500,
                "size": 72
            }
        ]}}
        r = mock_response(data)
        results = HomeResults("vesteda", r)
        assert len(results.homes) == 1
        assert results[0].address == "Kerkstraat 10"
        assert results[0].city == "Amsterdam"
        assert results[0].url == "https://vesteda.com/huurwoning/amsterdam/kerkstraat-10"
        assert results[0].price == 1500
        assert results[0].sqm == 72
        assert results[0].agency == "vesteda"

    def test_with_house_number_addition(self, mock_response):
        data = {"results": {"objects": [
            {
                "status": 1, "onlySixtyFivePlus": False,
                "street": "Hoofdweg", "houseNumber": "5", "houseNumberAddition": "A",
                "city": "Rotterdam", "url": "/huurwoning/rotterdam/hoofdweg-5a",
                "priceUnformatted": 1200
            }
        ]}}
        r = mock_response(data)
        results = HomeResults("vesteda", r)
        assert results[0].address == "Hoofdweg 5A"

    def test_filters_non_status_1(self, mock_response):
        data = {"results": {"objects": [
            {
                "status": 0, "onlySixtyFivePlus": False,
                "street": "Straat", "houseNumber": "1", "houseNumberAddition": None,
                "city": "Amsterdam", "url": "/a", "priceUnformatted": 1000
            },
            {
                "status": 2, "onlySixtyFivePlus": False,
                "street": "Straat", "houseNumber": "2", "houseNumberAddition": None,
                "city": "Amsterdam", "url": "/b", "priceUnformatted": 1000
            }
        ]}}
        r = mock_response(data)
        results = HomeResults("vesteda", r)
        assert len(results.homes) == 0

    def test_filters_sixty_five_plus(self, mock_response):
        data = {"results": {"objects": [
            {
                "status": 1, "onlySixtyFivePlus": True,
                "street": "Straat", "houseNumber": "1", "houseNumberAddition": None,
                "city": "Amsterdam", "url": "/a", "priceUnformatted": 1000
            }
        ]}}
        r = mock_response(data)
        results = HomeResults("vesteda", r)
        assert len(results.homes) == 0

    def test_empty_results(self, mock_response):
        data = {"results": {"objects": []}}
        r = mock_response(data)
        results = HomeResults("vesteda", r)
        assert len(results.homes) == 0


class TestParseVbt:
    def test_basic_parsing(self, mock_response):
        data = {"houses": [
            {
                "isBouwinvest": False,
                "address": {"house": "Kerkstraat 1", "city": "Utrecht"},
                "source": {"externalLink": "https://example.com/1"},
                "prices": {"rental": {"price": 1300}}
            }
        ]}
        r = mock_response(data)
        results = HomeResults("vbt", r)
        assert len(results.homes) == 1
        assert results[0].address == "Kerkstraat 1"
        assert results[0].city == "Utrecht"
        assert results[0].price == 1300
        assert results[0].agency == "vbt"

    def test_filters_bouwinvest(self, mock_response):
        data = {"houses": [
            {
                "isBouwinvest": True,
                "address": {"house": "Straat 1", "city": "Amsterdam"},
                "source": {"externalLink": "https://example.com/1"},
                "prices": {"rental": {"price": 1000}}
            }
        ]}
        r = mock_response(data)
        results = HomeResults("vbt", r)
        assert len(results.homes) == 0


class TestParseAlliantie:
    def test_basic_parsing(self, mock_response):
        data = {"data": [
            {
                "isInSelection": True,
                "address": "Dorpsstraat 5",
                "url": "huren/amsterdam/dorpsstraat-5-abc123",
                "price": "€ 1.200",
                "size": 55
            }
        ]}
        r = mock_response(data)
        results = HomeResults("alliantie", r)
        assert len(results.homes) == 1
        assert results[0].address == "Dorpsstraat 5"
        assert results[0].city == "Amsterdam"
        assert results[0].url == "https://ik-zoek.de-alliantie.nl/huren/amsterdam/dorpsstraat-5-abc123"
        assert results[0].price == 1200
        assert results[0].sqm == 55

    def test_filters_not_in_selection(self, mock_response):
        data = {"data": [
            {
                "isInSelection": False,
                "address": "Straat 1",
                "url": "huren/amsterdam/straat-1-abc",
                "price": "€ 1.000"
            }
        ]}
        r = mock_response(data)
        results = HomeResults("alliantie", r)
        assert len(results.homes) == 0


class TestParseKrk:
    def test_basic_parsing(self, mock_response):
        data = {"objects": [
            {
                "buy_or_rent": "rent",
                "availability_status": "Beschikbaar",
                "short_title": "Havenstraat 5",
                "place": "Rotterdam",
                "url": "https://krk.nl/havenstraat-5",
                "rent_price": 1100
            }
        ]}
        r = mock_response(data)
        results = HomeResults("krk", r)
        assert len(results.homes) == 1
        assert results[0].address == "Havenstraat 5"
        assert results[0].price == 1100

    def test_filters_non_rent(self, mock_response):
        data = {"objects": [
            {
                "buy_or_rent": "buy",
                "availability_status": "Beschikbaar",
                "short_title": "Straat 1", "place": "Amsterdam",
                "url": "https://krk.nl/1", "rent_price": 500
            }
        ]}
        r = mock_response(data)
        results = HomeResults("krk", r)
        assert len(results.homes) == 0


class TestParseWoonzeker:
    def test_basic_parsing_json_api(self, mock_response):
        data = {
            "data": [
                {
                    "slug": "van-kinsbergenstraat-109-b",
                    "import_type": "RentResident",
                    "status": {"label": "Beschikbaar", "code": "available"},
                    "address": {
                        "street": "Van Kinsbergenstraat",
                        "location": "Den Haag",
                        "house_number": "109B",
                        "house_number_extension": "B",
                    },
                    "handover": {"price": 1097, "price_formatted": "€ 1.097"},
                    "characteristic": {"living_area": 50},
                }
            ]
        }
        r = mock_response(data)
        r.headers = {"content-type": "application/json"}

        results = HomeResults("woonzeker", r)
        assert len(results.homes) == 1
        assert results[0].agency == "woonzeker"
        assert results[0].address == "Van Kinsbergenstraat 109B"
        assert results[0].city == "Den Haag"
        assert results[0].price == 1097
        assert results[0].sqm == 50
        assert results[0].url == "https://woonzeker.com/huur/woningen/van-kinsbergenstraat-109-b"

    def test_filters_unavailable_and_missing_house_number(self, mock_response):
        data = {
            "data": [
                {
                    "slug": "x",
                    "import_type": "RentResident",
                    "status": {"code": "unavailable"},
                    "address": {"street": "Straat", "location": "Den Haag", "house_number": "1"},
                    "handover": {"price": 1000},
                },
                {
                    "slug": "y",
                    "import_type": "RentResident",
                    "status": {"code": "available"},
                    "address": {"street": "Project", "location": "Den Haag", "house_number": ""},
                    "handover": {"price": 1000},
                },
            ]
        }
        r = mock_response(data)
        r.headers = {"content-type": "application/json"}

        results = HomeResults("woonzeker", r)
        assert len(results.homes) == 0

    def test_filters_unavailable(self, mock_response):
        data = {"objects": [
            {
                "buy_or_rent": "rent",
                "availability_status": "Verhuurd",
                "short_title": "Straat 1", "place": "Amsterdam",
                "url": "https://krk.nl/1", "rent_price": 500
            }
        ]}
        r = mock_response(data)
        results = HomeResults("krk", r)
        assert len(results.homes) == 0


class TestParseWoningnetDak:
    def test_basic_parsing(self, mock_response):
        data = {"data": {"PublicatieLijst": {"List": [
            {
                "PublicatieLabel": "Eengezinswoning",
                "Adres": {
                    "Straatnaam": "Dorpsweg",
                    "Huisnummer": "12",
                    "HuisnummerToevoeging": "",
                    "Woonplaats": "Zaandam"
                },
                "Eenheid": {"Brutohuur": "950.50", "WoonVertrekkenTotOpp": "76.00"},
                "Id": "pub123"
            }
        ]}}}
        r = mock_response(data)
        results = HomeResults("woningnet_dak", r)
        assert len(results.homes) == 1
        assert results[0].address == "Dorpsweg 12"
        assert results[0].city == "Zaandam"
        assert results[0].price == 950
        assert results[0].sqm == 76
        assert results[0].agency == "woningnet_dak"
        assert "dak.mijndak.nl" in results[0].url

    def test_with_house_number_addition(self, mock_response):
        data = {"data": {"PublicatieLijst": {"List": [
            {
                "PublicatieLabel": "Appartement",
                "Adres": {
                    "Straatnaam": "Dorpsweg",
                    "Huisnummer": "12",
                    "HuisnummerToevoeging": "B",
                    "Woonplaats": "Zaandam"
                },
                "Eenheid": {"Brutohuur": "800.0"},
                "Id": "pub456"
            }
        ]}}}
        r = mock_response(data)
        results = HomeResults("woningnet_dak", r)
        assert results[0].address == "Dorpsweg 12 B"

    def test_filters_seniorenwoning(self, mock_response):
        data = {"data": {"PublicatieLijst": {"List": [
            {
                "PublicatieLabel": "Seniorenwoning",
                "Adres": {"Straatnaam": "S", "Huisnummer": "1", "HuisnummerToevoeging": "", "Woonplaats": "Z"},
                "Eenheid": {"Brutohuur": "800.0"},
                "Id": "1"
            }
        ]}}}
        r = mock_response(data)
        results = HomeResults("woningnet_dak", r)
        assert len(results.homes) == 0

    def test_filters_zero_price(self, mock_response):
        data = {"data": {"PublicatieLijst": {"List": [
            {
                "PublicatieLabel": "Woning",
                "Adres": {"Straatnaam": "S", "Huisnummer": "1", "HuisnummerToevoeging": "", "Woonplaats": "Z"},
                "Eenheid": {"Brutohuur": "0.0"},
                "Id": "1"
            }
        ]}}}
        r = mock_response(data)
        results = HomeResults("woningnet_dak", r)
        assert len(results.homes) == 0


class TestParseHexia:
    def test_basic_parsing(self, mock_response):
        data = {"data": [
            {
                "rentBuy": "Huur",
                "city": {"name": "Leiden"},
                "street": "Breestraat",
                "houseNumber": "15",
                "houseNumberAddition": None,
                "netRent": "1250.00",
                "areaDwelling": 47,
                "urlKey": "breestraat-15"
            }
        ]}
        r = mock_response(data)
        results = HomeResults("hexia_hollandrijnland", r)
        assert len(results.homes) == 1
        assert results[0].address == "Breestraat 15"
        assert results[0].city == "Leiden"
        assert results[0].price == 1250
        assert results[0].agency == "hexia_hollandrijnland"
        assert results[0].sqm == 47
        assert "hureninhollandrijnland.nl" in results[0].url

    def test_with_house_number_addition(self, mock_response):
        data = {"data": [
            {
                "rentBuy": "Huur",
                "city": {"name": "Leiden"},
                "street": "Breestraat",
                "houseNumber": "15",
                "houseNumberAddition": "B",
                "netRent": "1100",
                "urlKey": "breestraat-15b"
            }
        ]}
        r = mock_response(data)
        results = HomeResults("hexia_hollandrijnland", r)
        assert results[0].address == "Breestraat 15 B"

    def test_filters_non_huur(self, mock_response):
        data = {"data": [
            {
                "rentBuy": "Koop",
                "city": {"name": "Leiden"},
                "street": "Breestraat",
                "houseNumber": "15",
                "houseNumberAddition": None,
                "netRent": "1250",
                "urlKey": "breestraat-15"
            }
        ]}
        r = mock_response(data)
        results = HomeResults("hexia_hollandrijnland", r)
        assert len(results.homes) == 0

    def test_filters_missing_fields(self, mock_response):
        data = {"data": [
            {
                "rentBuy": "Huur",
                "street": "Breestraat",
                "houseNumber": "15",
                "netRent": "1250",
                "urlKey": "breestraat-15"
                # Missing 'city'
            }
        ]}
        r = mock_response(data)
        results = HomeResults("hexia_hollandrijnland", r)
        assert len(results.homes) == 0

    def test_url_mapping_antares(self, mock_response):
        data = {"data": [
            {
                "rentBuy": "Huur",
                "city": {"name": "Venlo"},
                "street": "Markt",
                "houseNumber": "1",
                "houseNumberAddition": None,
                "netRent": "800",
                "urlKey": "markt-1"
            }
        ]}
        r = mock_response(data)
        results = HomeResults("hexia_antares", r)
        assert "thuisbijantares.nl" in results[0].url

    def test_filters_parking(self, mock_response):
        base = {
            "rentBuy": "Huur",
            "city": {"name": "Enschede"},
            "street": "Spicastraat",
            "houseNumber": "3",
            "houseNumberAddition": "",
            "netRent": 713,
            "urlKey": "21106-spicastraat-3-enschede",
        }
        data = {"data": [
            dict(base, dwellingType={"categorie": "woning"}),
            dict(base, street="De Archipel", houseNumber="16", netRent=55,
                 urlKey="23458-dearchipel-16-enschede", dwellingType={"categorie": "voorVoertuig"}),
        ]}
        r = mock_response(data)
        results = HomeResults("hexia_woninghuren", r)
        assert [h.address for h in results.homes] == ["Spicastraat 3"]

    def test_portal_result_key_woninghuren(self, mock_response):
        # Portal-hosted feeds wrap listings in "result" instead of "data"
        data = {
            "sAngularServiceData": "[]",
            "result": [{
                "rentBuy": "Huur",
                "dwellingType": {"categorie": "woning"},
                "city": {"name": "Enschede"},
                "street": "Spicastraat",
                "houseNumber": "3",
                "houseNumberAddition": "",
                "netRent": 713,
                "areaDwelling": 67,
                "urlKey": "21106-spicastraat-3-enschede",
            }],
        }
        r = mock_response(data)
        results = HomeResults("hexia_woninghuren", r)
        assert len(results.homes) == 1
        assert results[0].address == "Spicastraat 3"
        assert results[0].city == "Enschede"
        assert results[0].price == 713
        assert results[0].sqm == 67
        assert results[0].agency == "hexia_woninghuren"
        assert results[0].url == "https://www.woninghuren.nl/aanbod/te-huur/details/21106-spicastraat-3-enschede"


class TestParseWoonmatchwaterland:
    def test_basic_parsing(self, mock_response):
        next_data = {
            "props": {"pageProps": {"houses": [
                {
                    "address": {"street": "Hoofdstraat", "number": 10, "city": "Purmerend"},
                    "advert": "abc-123",
                    "details": {"grossrent": "1050.00"}
                }
            ]}}
        }
        html = f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(next_data)}</script></html>'
        r = mock_response(html)
        results = HomeResults("woonmatchwaterland", r)
        assert len(results.homes) == 1
        assert results[0].address == "Hoofdstraat 10"
        assert results[0].city == "Purmerend"
        assert results[0].price == 1050
        assert "woonmatchwaterland.nl/houses/abc-123" in results[0].url

    def test_no_script_tag(self, mock_response):
        html = "<html><body>No data here</body></html>"
        r = mock_response(html)
        results = HomeResults("woonmatchwaterland", r)
        assert len(results.homes) == 0

    def test_empty_houses(self, mock_response):
        next_data = {"props": {"pageProps": {"houses": []}}}
        html = f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(next_data)}</script></html>'
        r = mock_response(html)
        results = HomeResults("woonmatchwaterland", r)
        assert len(results.homes) == 0


class TestParseWoonnetRijnmond:
    def test_basic_parsing(self, mock_response):
        data = {"data": {"housingPublications": {"nodes": {"edges": [
            {
                "node": {
                    "unit": {
                        "location": {"addressLine1": "Wijnhaven 20", "addressLine2": "Rotterdam"},
                        "slug": {"value": "wijnhaven-20"},
                        "basicRent": {"exact": 1350}
                    }
                }
            }
        ]}}}}
        r = mock_response(data)
        results = HomeResults("woonnet_rijnmond", r)
        assert len(results.homes) == 1
        assert results[0].address == "Wijnhaven 20"
        assert results[0].city == "Rotterdam"
        assert results[0].price == 1350
        assert "woonnetrijnmond.nl" in results[0].url

    def test_empty_edges(self, mock_response):
        data = {"data": {"housingPublications": {"nodes": {"edges": []}}}}
        r = mock_response(data)
        results = HomeResults("woonnet_rijnmond", r)
        assert len(results.homes) == 0


class TestParseWoonin:
    def test_basic_parsing(self, mock_response):
        data = {"objects": [
            {
                "type": "huur",
                "verhuurd": False,
                "straat": "Prinsengracht",
                "huisnummer": "100",
                "plaats": "Amsterdam",
                "url": "/woning/prinsengracht-100",
                "vraagPrijs": "€ 1.800"
            }
        ]}
        r = mock_response(data)
        results = HomeResults("woonin", r)
        assert len(results.homes) == 1
        assert results[0].address == "Prinsengracht 100"
        assert results[0].city == "Amsterdam"
        assert results[0].price == 1800
        assert "ik-zoek.woonin.nl/woning/prinsengracht-100" in results[0].url

    def test_filters_rented(self, mock_response):
        data = {"objects": [
            {
                "type": "huur",
                "verhuurd": True,
                "straat": "Straat 1", "plaats": "Amsterdam",
                "url": "/1", "vraagPrijs": "€ 1.000"
            }
        ]}
        r = mock_response(data)
        results = HomeResults("woonin", r)
        assert len(results.homes) == 0

    def test_filters_non_huur(self, mock_response):
        data = {"objects": [
            {
                "type": "koop",
                "verhuurd": False,
                "straat": "Straat 1", "plaats": "Amsterdam",
                "url": "/1", "vraagPrijs": "€ 1.000"
            }
        ]}
        r = mock_response(data)
        results = HomeResults("woonin", r)
        assert len(results.homes) == 0

    def test_filters_unavailable_and_requires_house_number(self, mock_response):
        data = {"objects": [
            {
                "type": "huur",
                "verhuurd": False,
                "className": "unavailable",
                "straat": "Straat",
                "huisnummer": "1",
                "plaats": "Amsterdam",
                "url": "/1",
                "vraagPrijs": "€ 1.000"
            },
            {
                "type": "huur",
                "verhuurd": False,
                "straat": "Projectnaam",
                "plaats": "Amsterdam",
                "url": "/2",
                "vraagPrijs": "€ 1.000"
            }
        ]}
        r = mock_response(data)
        results = HomeResults("woonin", r)
        assert len(results.homes) == 0


class TestParseFunda:
    def test_basic_parsing(self, mock_response):
        data = {"responses": [{"hits": {"hits": [
            {
                "_source": {
                    "address": {
                        "street_name": "Herengracht",
                        "house_number": "100",
                        "city": "Amsterdam"
                    },
                    "floor_area": [75],
                    "price": {"rent_price": [2500]},
                    "object_detail_page_relative_url": "/huur/amsterdam/herengracht-100"
                }
            }
        ]}}]}
        r = mock_response(data)
        results = HomeResults("funda", r)
        assert len(results.homes) == 1
        assert results[0].address == "Herengracht 100"
        assert results[0].city == "Amsterdam"
        assert results[0].price == 2500
        assert results[0].sqm == 75
        assert "funda.nl" in results[0].url

    def test_with_suffix(self, mock_response):
        data = {"responses": [{"hits": {"hits": [
            {
                "_source": {
                    "address": {
                        "street_name": "Herengracht",
                        "house_number": "100",
                        "house_number_suffix": "A",
                        "city": "Amsterdam"
                    },
                    "price": {"rent_price": [2000]},
                    "object_detail_page_relative_url": "/huur/amsterdam/herengracht-100a"
                }
            }
        ]}}]}
        r = mock_response(data)
        results = HomeResults("funda", r)
        assert results[0].address == "Herengracht 100 A"

    def test_suffix_with_dash(self, mock_response):
        data = {"responses": [{"hits": {"hits": [
            {
                "_source": {
                    "address": {
                        "street_name": "Herengracht",
                        "house_number": "100",
                        "house_number_suffix": "-1",
                        "city": "Amsterdam"
                    },
                    "price": {"rent_price": [2000]},
                    "object_detail_page_relative_url": "/huur/amsterdam/herengracht-100-1"
                }
            }
        ]}}]}
        r = mock_response(data)
        results = HomeResults("funda", r)
        assert results[0].address == "Herengracht 100-1"

    def test_filters_missing_house_number(self, mock_response):
        data = {"responses": [{"hits": {"hits": [
            {
                "_source": {
                    "address": {"street_name": "Project", "city": "Amsterdam"},
                    "price": {"rent_price": [1000]},
                    "object_detail_page_relative_url": "/huur/amsterdam/project"
                }
            }
        ]}}]}
        r = mock_response(data)
        results = HomeResults("funda", r)
        assert len(results.homes) == 0

    def test_filters_missing_rent_price(self, mock_response):
        data = {"responses": [{"hits": {"hits": [
            {
                "_source": {
                    "address": {"street_name": "Straat", "house_number": "1", "city": "Amsterdam"},
                    "price": {},
                    "object_detail_page_relative_url": "/huur/amsterdam/straat-1"
                }
            }
        ]}}]}
        r = mock_response(data)
        results = HomeResults("funda", r)
        assert len(results.homes) == 0

    def test_missing_floor_area_keeps_unknown(self, mock_response):
        data = {"responses": [{"hits": {"hits": [
            {
                "_source": {
                    "address": {"street_name": "Herengracht", "house_number": "100", "city": "Amsterdam"},
                    "price": {"rent_price": [2500]},
                    "object_detail_page_relative_url": "/huur/amsterdam/herengracht-100"
                }
            }
        ]}}]}
        r = mock_response(data)
        results = HomeResults("funda", r)
        assert len(results.homes) == 1
        assert results[0].sqm == -1

    def test_error_response_surfaces_cause(self, mock_response):
        # Funda's _msearch returns HTTP 200 with a per-query error instead of
        # `hits`; the parser should raise a descriptive error, not KeyError.
        data = {"responses": [{
            "error": {"type": "search_phase_execution_exception", "reason": "all shards failed"},
            "status": 400,
        }]}
        r = mock_response(data)
        with pytest.raises(ValueError, match="Funda returned no hits"):
            HomeResults("funda", r)


def rebo_listing(**kw):
    listing = {
        "street": "Kerkweg", "house_number": "5", "house_number_addon": "",
        "city": "Delft", "rental_price": 1200, "surface_living": 66,
        "url": "/nl/aanbod/abc-kerkweg-5-2611-aa-delft",
        "private": False,
        "type": {"value": "rent", "label": "Huur", "key": "rent"},
        "status_mapped": {"value": "for_rent", "label": "Te huur", "key": "for_rent"},
    }
    listing.update(kw)
    return listing


class TestParseRebo:
    def test_basic_parsing(self, mock_response):
        results = HomeResults("rebo", mock_response({"data": [rebo_listing()]}))
        assert len(results.homes) == 1
        assert results[0].address == "Kerkweg 5"
        assert results[0].city == "Delft"
        assert results[0].price == 1200
        assert results[0].sqm == 66
        assert results[0].url == "https://www.rebogroep.nl/nl/aanbod/abc-kerkweg-5-2611-aa-delft"

    def test_empty_data(self, mock_response):
        results = HomeResults("rebo", mock_response({"data": []}))
        assert len(results.homes) == 0

    def test_house_number_addon(self, mock_response):
        data = {"data": [
            rebo_listing(house_number_addon="A"),
            rebo_listing(street="Laan", house_number_addon="2"),
        ]}
        results = HomeResults("rebo", mock_response(data))
        assert [h.address for h in results.homes] == ["Kerkweg 5A", "Laan 5-2"]

    def test_filters_unavailable(self, mock_response):
        def status(key):
            return {"value": key, "label": key, "key": key}
        data = {"data": [
            rebo_listing(street="Optie", status_mapped=status("on_option")),
            rebo_listing(street="Verhuurd", status_mapped=status("rented")),
            rebo_listing(street="Gereserveerd", status_mapped=status("reserved")),
            rebo_listing(street="Koop", type={"value": "sales", "label": "Koop", "key": "sales"}),
            rebo_listing(street="Vrij"),
        ]}
        results = HomeResults("rebo", mock_response(data))
        assert [h.address for h in results.homes] == ["Vrij 5"]

    def test_skips_missing_house_number(self, mock_response):
        data = {"data": [rebo_listing(house_number=""), rebo_listing(house_number=None)]}
        assert len(HomeResults("rebo", mock_response(data)).homes) == 0

    def test_bad_listing_does_not_drop_others(self, mock_response):
        data = {"data": [
            rebo_listing(street="Kapot", rental_price=None),
            rebo_listing(street="Geen url", url=None),
            {"status_mapped": None},
            rebo_listing(),
        ]}
        results = HomeResults("rebo", mock_response(data))
        assert [h.address for h in results.homes] == ["Kerkweg 5"]


class TestParseNmg:
    def test_basic_parsing(self, mock_response):
        html = """<html><article class="house huur">
            <a class="house__overlay" href="https://nmg.nl/woning/1"></a>
            <div class="house__content">
                <div class="house__heading"><h2>Dorpsstraat 5\t\t\t\t<span>Leiden</span></h2></div>
            </div>
            <div class="house__list-item"><span class="house__icon--value"></span><span>€ 1.100</span></div>
        </article></html>"""
        r = mock_response(html)
        results = HomeResults("nmg", r)
        assert len(results.homes) == 1
        assert results[0].address == "Dorpsstraat 5"
        assert results[0].city == "Leiden"
        assert results[0].price == 1100
        assert results[0].url == "https://nmg.nl/woning/1"


class TestParseVbo:
    def test_basic_parsing(self, mock_response):
        html = """<html><a class="propertyLink" href="https://vbo.nl/woning/1">
            <span class="street">Marktplein 3</span>
            <span class="city">Gouda</span>
            <span class="price">€ 950,- p/m</span>
            <ul><li><span class="icon icon-meter"></span> 55 m²</li></ul>
        </a></html>"""
        r = mock_response(html)
        results = HomeResults("vbo", r)
        assert len(results.homes) == 1
        assert results[0].address == "Marktplein 3"
        assert results[0].city == "Gouda"
        assert results[0].price == 950
        assert results[0].url == "https://vbo.nl/woning/1"
        assert results[0].sqm == 55


class TestParseAtta:
    def test_basic_parsing(self, mock_response):
        html = """<html><div class="list__object">
            <a href="https://atta.nl/woning/1"></a>
            <div class="object-list__address">Stationsstraat 8</div>
            <div class="object-list__city"> Haarlem </div>
            <div class="object-list__price">€ 1.350</div>
        </div></html>"""
        r = mock_response(html)
        results = HomeResults("atta", r)
        assert len(results.homes) == 1
        assert results[0].address == "Stationsstraat 8"
        assert results[0].city == "Haarlem"
        assert results[0].price == 1350


class TestParseOoms:
    def test_basic_parsing(self, mock_response):
        data = {"objects": [
            {
                "filters": {"buy_rent": "rent"},
                "slug": "laan-van-meerdervoort-10",
                "street_name": "Laan van Meerdervoort",
                "house_number": "10",
                "house_number_addition": "A",
                "place": "Den Haag",
                "rent_price": 1400
            }
        ]}
        r = mock_response(data)
        results = HomeResults("ooms", r)
        assert len(results.homes) == 1
        assert results[0].address == "Laan van Meerdervoort 10 A"
        assert results[0].city == "Den Haag"
        assert results[0].price == 1400

    def test_none_addition(self, mock_response):
        data = {"objects": [
            {
                "filters": {"buy_rent": "rent"},
                "slug": "straat-1",
                "street_name": "Straat",
                "house_number": "1",
                "house_number_addition": None,
                "place": "Amsterdam",
                "rent_price": 1000
            }
        ]}
        r = mock_response(data)
        results = HomeResults("ooms", r)
        assert results[0].address == "Straat 1 "

    def test_filters_non_rent(self, mock_response):
        data = {"objects": [
            {
                "filters": {"buy_rent": "buy"},
                "slug": "straat-1",
                "street_name": "Straat",
                "house_number": "1",
                "house_number_addition": None,
                "place": "Amsterdam",
                "rent_price": 0
            }
        ]}
        r = mock_response(data)
        results = HomeResults("ooms", r)
        assert len(results.homes) == 0


class TestParseEntree:
    @staticmethod
    def _listing(address="Kerkplein 5", usage="STANDARD", unit_type="Eengezinswoning", total=105040000):
        return {"node": {"id": "1", "unit": {
            "slug": {"value": "Arnhem-Kerkplein-5-abc=="},
            "unitUsageType": usage,
            "basicRent": {"exact": 959.71},
            "location": {"addressLine1": address, "addressLine2": "Arnhem"},
            "types": {"edges": [{"node": {"name": unit_type}}] if unit_type else []},
            "dimensions": {"edges": [
                {"node": {"area": "LIVING_ROOM", "surfaceArea": 31610000}},
                {"node": {"area": "TOTAL", "surfaceArea": total}},
            ]},
        }}}

    @staticmethod
    def _parse(mock_response, *listings):
        data = {"data": {"housingPublications": {"nodes": {"edges": list(listings)}}}}
        return HomeResults("entree", mock_response(data))

    def test_basic_parsing(self, mock_response):
        results = self._parse(mock_response, self._listing())
        assert len(results.homes) == 1
        assert results[0].address == "Kerkplein 5"
        assert results[0].city == "Arnhem"
        assert results[0].price == 959
        assert results[0].sqm == 105
        assert results[0].url == "https://www.entree.nu/nl-NL/aanbod/advertentie/Arnhem-Kerkplein-5-abc=="

    def test_unknown_surface(self, mock_response):
        results = self._parse(mock_response, self._listing(total=0))
        assert results[0].sqm == -1

    def test_missing_dimensions(self, mock_response):
        listing = self._listing()
        listing["node"]["unit"]["dimensions"] = None
        results = self._parse(mock_response, listing)
        assert len(results.homes) == 1
        assert results[0].sqm == -1

    def test_address_addition(self, mock_response):
        results = self._parse(mock_response, self._listing("Kerkplein 5B"), self._listing("Veerpolderstraat 103 -1"))
        assert [h.address for h in results.homes] == ["Kerkplein 5B", "Veerpolderstraat 103-1"]

    @pytest.mark.parametrize("unit_type", ["Garage", "Parkeerplaats"])
    def test_filters_parking(self, mock_response, unit_type):
        results = self._parse(mock_response, self._listing(unit_type=unit_type))
        assert len(results.homes) == 0

    @pytest.mark.parametrize("usage", ["COMPLEX", "CLUSTER"])
    def test_filters_projects(self, mock_response, usage):
        results = self._parse(mock_response, self._listing(usage=usage))
        assert len(results.homes) == 0

    def test_filters_address_without_house_number(self, mock_response):
        results = self._parse(mock_response, self._listing("Oude Bongerd  "))
        assert len(results.homes) == 0

    def test_error_response_raises(self, mock_response):
        with pytest.raises(TypeError):
            HomeResults("entree", mock_response({"errors": [{"message": "x"}], "data": {"housingPublications": None}}))


class TestParse123wonen:
    def test_basic_parsing(self, mock_response):
        data = {"pointers": [
            {
                "transaction": "Verhuur",
                "detailurl": "woning/kerkstraat-10-amsterdam",
                "address": "Kerkstraat",
                "address_num": "10",
                "address_num_extra": "",
                "city": "Amsterdam",
                "price": 1600
            }
        ]}
        r = mock_response(data)
        results = HomeResults("123wonen", r)
        assert len(results.homes) == 1
        assert results[0].address == "Kerkstraat 10"
        assert results[0].city == "Amsterdam"
        assert results[0].price == 1600
        assert "123wonen.nl" in results[0].url

    def test_with_num_extra(self, mock_response):
        data = {"pointers": [
            {
                "transaction": "Verhuur",
                "detailurl": "woning/kerkstraat-10a",
                "address": "Kerkstraat",
                "address_num": "10",
                "address_num_extra": "A",
                "city": "Amsterdam",
                "price": 1400
            }
        ]}
        r = mock_response(data)
        results = HomeResults("123wonen", r)
        assert results[0].address == "Kerkstraat 10A"

    def test_filters_non_verhuur(self, mock_response):
        data = {"pointers": [
            {
                "transaction": "Verkoop",
                "detailurl": "woning/straat-1",
                "address": "Straat", "address_num": "1", "address_num_extra": "",
                "city": "Amsterdam", "price": 500000
            }
        ]}
        r = mock_response(data)
        results = HomeResults("123wonen", r)
        assert len(results.homes) == 0


class TestParseWoonzeker:
    def _make_nuxt_html(self, rent_items, mapping=None):
        """Build minimal Nuxt IIFE HTML for woonzeker parser testing."""
        if mapping is None:
            mapping = {}

        # Build function args and params
        func_args = list(mapping.keys()) if mapping else ["a"]
        params = list(mapping.values()) if mapping else ['"unused"']

        func_args_str = ",".join(func_args)
        params_str = ",".join(params)

        rent_js = json.dumps(rent_items)

        script = f"""<script></script>
<script></script>
<script></script>
<script>window.__NUXT__=(function({func_args_str}){{return {{rent:{rent_js},configuration:[]}}}})({params_str}));</script>"""
        return f"<html>{script}</html>"

    def test_basic_parsing(self, mock_response):
        rent_items = [
            {
                "mappedStatus": "available",
                "slug": "kerkstraat-10",
                "address": {
                    "street": "Kerkstraat",
                    "houseNumber": "10",
                    "houseNumberExtension": "",
                    "location": "Breda"
                },
                "handover": {"price": 1100}
            }
        ]
        html = self._make_nuxt_html(rent_items)
        r = mock_response(html)
        results = HomeResults("woonzeker", r)
        assert len(results.homes) == 1
        assert results[0].address == "Kerkstraat 10"
        assert results[0].city == "Breda"
        assert results[0].price == 1100
        assert "woonzeker.com/aanbod/" in results[0].url

    def test_filters_onder_optie(self, mock_response):
        rent_items = [
            {
                "mappedStatus": "onder optie",
                "slug": "straat-1",
                "address": {
                    "street": "Straat",
                    "houseNumber": "1",
                    "houseNumberExtension": "",
                    "location": "Breda"
                },
                "handover": {"price": 1000}
            }
        ]
        html = self._make_nuxt_html(rent_items)
        r = mock_response(html)
        results = HomeResults("woonzeker", r)
        assert len(results.homes) == 0

    def test_with_extension_in_slug(self, mock_response):
        rent_items = [
            {
                "mappedStatus": "available",
                "slug": "kerkstraat-10-a",
                "address": {
                    "street": "Kerkstraat",
                    "houseNumber": "10",
                    "houseNumberExtension": "A",
                    "location": "Breda"
                },
                "handover": {"price": 1100}
            }
        ]
        html = self._make_nuxt_html(rent_items)
        r = mock_response(html)
        results = HomeResults("woonzeker", r)
        assert len(results.homes) == 1
        assert results[0].address == "Kerkstraat 10 A"


class TestParseRoofz:
    def _make_response(self, mock_response, listings, meta=None):
        """Build a mock JSON API response for roofz parser testing."""
        payload = {"data": listings, "meta": meta or {"last_page": 1}}
        r = mock_response(payload)
        r.json.return_value = payload
        r.url = "https://roofz.eu/api/ms/listing/properties"
        return r

    def _listing(self, street="Kerkstraat", house_number="10",
                 addition="", city="Amsterdam", price=1500,
                 slug="kerkstraat-10", status_code="available",
                 stage="available", living_area=75):
        listing = {
            "status": {"code": status_code, "label": status_code.title()},
            "stage": stage,
            "slug": slug,
            "address": {
                "street": street,
                "house_number": house_number,
                "house_number_addition": addition,
                "location": city,
            },
            "handover": {"price": price},
        }
        if living_area is not None:
            listing["characteristic"] = {"living_area": living_area}
        return listing

    def test_basic_parsing(self, mock_response):
        r = self._make_response(mock_response, [self._listing()])
        results = HomeResults("roofz", r)
        assert len(results.homes) == 1
        assert results[0].address == "Kerkstraat 10"
        assert results[0].city == "Amsterdam"
        assert results[0].price == 1500
        assert results[0].sqm == 75
        assert results[0].url == "https://roofz.eu/huur/woningen/kerkstraat-10"

    def test_missing_living_area(self, mock_response):
        r = self._make_response(mock_response, [self._listing(living_area=None)])
        results = HomeResults("roofz", r)
        assert results[0].sqm == -1

    def test_with_addition(self, mock_response):
        r = self._make_response(mock_response, [
            self._listing(addition="A", slug="kerkstraat-10a"),
        ])
        results = HomeResults("roofz", r)
        assert results[0].address == "Kerkstraat 10 A"

    def test_filters_occupied(self, mock_response):
        r = self._make_response(mock_response, [
            self._listing(status_code="occupied", stage="occupied"),
        ])
        results = HomeResults("roofz", r)
        assert len(results.homes) == 0

    def test_filters_unavailable(self, mock_response):
        r = self._make_response(mock_response, [
            self._listing(status_code="unavailable", stage="option"),
        ])
        results = HomeResults("roofz", r)
        assert len(results.homes) == 0

    def test_filters_option_stage(self, mock_response):
        r = self._make_response(mock_response, [
            self._listing(status_code="available", stage="option"),
        ])
        results = HomeResults("roofz", r)
        assert len(results.homes) == 0

    def test_filters_missing_street(self, mock_response):
        r = self._make_response(mock_response, [
            self._listing(street=""),
        ])
        results = HomeResults("roofz", r)
        assert len(results.homes) == 0

    def test_empty_data(self, mock_response):
        r = self._make_response(mock_response, [])
        results = HomeResults("roofz", r)
        assert len(results.homes) == 0


class TestParseVanderLinden:
    def _make_listing_html(self, address="Kerkstraat 10", city="Leiden",
                           price="€ 1.200 per maand", url="/woning/1", sqm_text=None,
                           label=None, include_all=True):
        html = '<div class="woninginfo">'
        if label:
            html += f'<div class="fotolabel">{label}</div>'
        if include_all:
            html += f'<strong>{address}</strong>'
            html += f'<div class="text-80 mb-0">{city}</div>'
            html += f'<div class="mt-2">{price}</div>'
            if sqm_text is not None:
                html += f'<div class="text-80 mt-3 position-relative"><span class="me-2"><span class="kikol kiko-square-footage"></span> {sqm_text}</span></div>'
            html += f'<a class="blocklink" href="{url}"></a>'
        html += '</div>'
        return f"<html>{html}</html>"

    def test_basic_parsing(self, mock_response):
        html = self._make_listing_html(sqm_text="25 m²")
        r = mock_response(html)
        results = HomeResults("vanderlinden", r)
        assert len(results.homes) == 1
        assert results[0].address == "Kerkstraat 10"
        assert results[0].city == "Leiden"
        assert results[0].price == 1200
        assert results[0].sqm == 25
        assert "vanderlinden.nl/woning/1" in results[0].url

    def test_filters_onder_optie(self, mock_response):
        html = self._make_listing_html(label="Onder optie")
        r = mock_response(html)
        results = HomeResults("vanderlinden", r)
        assert len(results.homes) == 0

    def test_filters_no_house_number(self, mock_response):
        html = self._make_listing_html(address="Nieuwbouwproject")
        r = mock_response(html)
        results = HomeResults("vanderlinden", r)
        assert len(results.homes) == 0

    def test_price_range_takes_lowest(self, mock_response):
        html = self._make_listing_html(price="€ 1.090 - 1.160")
        r = mock_response(html)
        results = HomeResults("vanderlinden", r)
        assert results[0].price == 1090

    def test_skips_op_aanvraag(self, mock_response):
        html = self._make_listing_html(price="Op aanvraag")
        r = mock_response(html)
        results = HomeResults("vanderlinden", r)
        assert len(results.homes) == 0

    def test_missing_elements(self, mock_response):
        html = self._make_listing_html(include_all=False)
        r = mock_response(html)
        results = HomeResults("vanderlinden", r)
        assert len(results.homes) == 0


class TestParseHoekstra:
    def test_parses_api_payload(self, mock_response):
        data = {
            "items": [
                {
                    "id": "abc-123",
                    "status": "Beschikbaar",
                    "street": "Kerkstraat",
                    "houseNumber": "10",
                    "houseNumberAddition": "A",
                    "city": "Leeuwarden",
                    "rentPrice": "1250"
                }
            ]
        }
        r = mock_response(data)
        results = HomeResults("hoekstra", r)
        assert len(results.homes) == 1
        assert results[0].address == "Kerkstraat 10A"
        assert results[0].city == "Leeuwarden"
        assert results[0].price == 1250
        assert results[0].url == "https://verhuur.makelaardijhoekstra.nl/property-detail.html?id=abc-123"

    def test_api_filters_unavailable_status(self, mock_response):
        data = {
            "items": [
                {
                    "id": "x-1",
                    "status": "Onder Optie",
                    "street": "Kerkstraat",
                    "houseNumber": "10",
                    "city": "Leeuwarden",
                    "rentPrice": "1250"
                },
                {
                    "id": "x-2",
                    "status": "Verhuurd",
                    "street": "Havenstraat",
                    "houseNumber": "5",
                    "city": "Drachten",
                    "rentPrice": "995"
                }
            ]
        }
        r = mock_response(data)
        results = HomeResults("hoekstra", r)
        assert len(results.homes) == 0

    def test_api_filters_other_unavailable_statuses(self, mock_response):
        data = {
            "items": [
                {
                    "id": "x-3",
                    "status": "RentedWithReservation",
                    "street": "Astraat",
                    "houseNumber": "1",
                    "city": "Leeuwarden",
                    "rentPrice": "1000"
                },
                {
                    "id": "x-4",
                    "status": "Withdrawn",
                    "street": "Bstraat",
                    "houseNumber": "2",
                    "city": "Drachten",
                    "rentPrice": "1100"
                }
            ]
        }
        r = mock_response(data)
        results = HomeResults("hoekstra", r)
        assert len(results.homes) == 0

    def test_api_accepts_available_from_availability_field(self, mock_response):
        data = {
            "items": [
                {
                    "id": "x-5",
                    "status": "",
                    "availability": {"availability": "Immediatelly"},
                    "street": "Cstraat",
                    "houseNumber": "3",
                    "city": "Sneek",
                    "rentPrice": "1200"
                }
            ]
        }
        r = mock_response(data)
        results = HomeResults("hoekstra", r)
        assert len(results.homes) == 1
        assert results[0].address == "Cstraat 3"
        assert results[0].city == "Sneek"
        assert results[0].price == 1200

    def test_parses_json_ld_itemlist(self, mock_response):
        data = {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "item": {
                        "@type": "Apartment",
                        "name": "Kerkstraat 10, Leeuwarden",
                        "url": "/aanbod/kerkstraat-10",
                        "address": {
                            "@type": "PostalAddress",
                            "streetAddress": "Kerkstraat 10",
                            "addressLocality": "Leeuwarden"
                        },
                        "offers": {
                            "@type": "Offer",
                            "price": "1.250",
                            "availability": "https://schema.org/InStock"
                        }
                    }
                }
            ]
        }
        html = f'<html><script type="application/ld+json">{json.dumps(data)}</script></html>'
        r = mock_response(html)
        results = HomeResults("hoekstra", r)
        assert len(results.homes) == 1
        assert results[0].address == "Kerkstraat 10"
        assert results[0].city == "Leeuwarden"
        assert results[0].price == 1250
        assert results[0].agency == "hoekstra"
        assert results[0].url == "https://verhuur.makelaardijhoekstra.nl/aanbod/kerkstraat-10"

    def test_filters_unavailable(self, mock_response):
        data = {
            "@type": "Apartment",
            "name": "Havenstraat 5, Drachten",
            "url": "/aanbod/havenstraat-5",
            "address": {
                "streetAddress": "Havenstraat 5",
                "addressLocality": "Drachten"
            },
            "offers": {
                "price": "995",
                "availability": "Verhuurd"
            }
        }
        html = f'<html><script type="application/ld+json">{json.dumps(data)}</script></html>'
        r = mock_response(html)
        results = HomeResults("hoekstra", r)
        assert len(results.homes) == 0

    def test_filters_no_house_number(self, mock_response):
        data = {
            "@type": "Apartment",
            "name": "Nieuwbouwproject, Heerenveen",
            "url": "/aanbod/nieuwbouwproject",
            "address": {
                "streetAddress": "Nieuwbouwproject",
                "addressLocality": "Heerenveen"
            },
            "offers": {"price": "1200"}
        }
        html = f'<html><script type="application/ld+json">{json.dumps(data)}</script></html>'
        r = mock_response(html)
        results = HomeResults("hoekstra", r)
        assert len(results.homes) == 0

    def test_html_fallback(self, mock_response):
        html = """
        <html>
            <article>
                <a href="/aanbod/sneek/klein-3">Bekijk</a>
                <h2 class="address">Klein 3</h2>
                <div class="city">Sneek</div>
                <div>€ 1.050 p/m</div>
            </article>
        </html>
        """
        r = mock_response(html)
        results = HomeResults("hoekstra", r)
        assert len(results.homes) == 1
        assert results[0].address == "Klein 3"
        assert results[0].city == "Sneek"
        assert results[0].price == 1050
        assert results[0].url == "https://verhuur.makelaardijhoekstra.nl/aanbod/sneek/klein-3"


class TestParseWooove:
    def test_basic_parsing(self, mock_response):
        html = """
        <div class="woningList clearer row">
            <a href="/Rotterdam/K.P.%20van%20der%20Mandelelaan-130-1105/35252304/tehuur.html">
                <div class="object">
                    <h2 class="adresregel">
                        <span class="straat"> K.P. van der Mandelelaan 130-1105</span>
                        <span class="plaats">Rotterdam</span>
                    </h2>
                    <div class="prijs">
                        <div>Huurprijs:&nbsp;€ 1.625,- p/m</div>
                    </div>
                </div>
            </a>
        </div>
        """
        r = mock_response(html)
        results = HomeResults("wooove", r)
        assert len(results.homes) == 1
        assert results[0].agency == "wooove"
        assert results[0].address == "K.P. van der Mandelelaan 130-1105"
        assert results[0].city == "Rotterdam"
        assert results[0].price == 1625
        assert results[0].url == "https://hurenbijwooove.nl/Rotterdam/K.P.%20van%20der%20Mandelelaan-130-1105/35252304/tehuur.html"

    @pytest.mark.parametrize("surface, sqm", [("<div>Woonoppervlak: 49 m²</div>", 49), ("<div>Woonoppervlak: 0 m²</div>", -1), ("", -1)])
    def test_sqm(self, mock_response, surface, sqm):
        html = f"""
        <div class="woningList">
            <a href="/Amsterdam/Hullenbergweg-22B81/35101555/tehuur.html">
                <h2 class="adresregel"><span class="straat"> Hullenbergweg 22B81</span><span class="plaats">Amsterdam</span></h2>
                <div class="extrainfo"><div>Kamers: 2</div>{surface}
                    <div class="prijs"><div>Huurprijs: € 1.307,- p/m</div></div></div>
            </a>
        </div>
        """
        results = HomeResults("wooove", mock_response(html))
        assert (results[0].price, results[0].sqm) == (1307, sqm)

    def test_filters_unavailable_status(self, mock_response):
        html = """
        <div class="woningList clearer row">
            <a href="/Amsterdam/Koningin%20Wilhelminaplein-224/35249377/tehuur.html">
                <span class="statusbutton">Verhuurd onder voorbehoud</span>
                <h2 class="adresregel">
                    <span class="straat"> Koningin Wilhelminaplein 224</span>
                    <span class="plaats">Amsterdam</span>
                </h2>
                <div class="prijs"><div>Huurprijs:&nbsp;€ 1.870,- p/m</div></div>
            </a>
        </div>
        """
        r = mock_response(html)
        results = HomeResults("wooove", r)
        assert len(results.homes) == 0

    def test_filters_address_without_trackable_house_number(self, mock_response):
        html = """
        <div class="woningList clearer row">
            <a href="/Maastricht/Vijfharingenstraat-0ong/35267093/tehuur.html">
                <h2 class="adresregel">
                    <span class="straat"> Vijfharingenstraat 0ong</span>
                    <span class="plaats">Maastricht</span>
                </h2>
                <div class="prijs"><div>Huurprijs:&nbsp;€ 1.750,- p/m</div></div>
            </a>
        </div>
        """
        r = mock_response(html)
        results = HomeResults("wooove", r)
        assert len(results.homes) == 0


class TestParseIkwilhuren:
    def test_basic_parsing(self, mock_response):
        html = """
        <div class="card card-woning">
            <div class="card-body d-flex flex-column">
                <span class="card-title h5 text-secondary mb-0">
                    <a class="stretched-link" href="/object/amsterdam-1014ag-8-e4-molenwerf-ppl-133-f2ab4e4cb26a0c328f49a21c026f7559/">
                        Appartement Molenwerf + PPL 133 8 E4
                    </a>
                </span>
                <span>1014AG Amsterdam</span>
                <span class="small"><span>Direct beschikbaar</span></span>
                <div class="pt-4 dotted-spans mt-auto">
                    <span class="fw-bold">€ 1.625,- /mnd</span>
                </div>
            </div>
        </div>
        """
        r = mock_response(html)
        results = HomeResults("ikwilhuren", r)
        assert len(results.homes) == 1
        assert results[0].agency == "ikwilhuren"
        assert results[0].address == "Molenwerf + PPL 133 8 E4"
        assert results[0].city == "Amsterdam"
        assert results[0].price == 1625
        assert results[0].url == "https://ikwilhuren.nu/object/amsterdam-1014ag-8-e4-molenwerf-ppl-133-f2ab4e4cb26a0c328f49a21c026f7559/"

    def test_filters_unavailable_status(self, mock_response):
        html = """
        <div class="card card-woning">
            <div class="card-img-top">
                <span class="badge">Verhuurd onder voorbehoud</span>
            </div>
            <div class="card-body d-flex flex-column">
                <span class="card-title h5 text-secondary mb-0">
                    <a class="stretched-link" href="/object/x/">Appartement Teststraat 10</a>
                </span>
                <span>1011AA Amsterdam</span>
                <div class="pt-4 dotted-spans mt-auto">
                    <span class="fw-bold">€ 1.000,- /mnd</span>
                </div>
            </div>
        </div>
        """
        r = mock_response(html)
        results = HomeResults("ikwilhuren", r)
        assert len(results.homes) == 0

    def test_filters_address_without_house_number(self, mock_response):
        html = """
        <div class="card card-woning">
            <div class="card-body d-flex flex-column">
                <span class="card-title h5 text-secondary mb-0">
                    <a class="stretched-link" href="/object/x/">Appartement Nieuwbouwproject</a>
                </span>
                <span>1011AA Amsterdam</span>
                <div class="pt-4 dotted-spans mt-auto">
                    <span class="fw-bold">€ 1.000,- /mnd</span>
                </div>
            </div>
        </div>
        """
        r = mock_response(html)
        results = HomeResults("ikwilhuren", r)
        assert len(results.homes) == 0


class TestParseBeumer:
    def test_basic_parsing(self, mock_response):
        html = """
        <a href="https://www.beumer.nl/wonen/object/erroll-garnerstraat-113-utrecht/" class="card-house">
            <div class="offer">
                <div class="card-house__thumb">
                    <div class="card-house__label__holder">
                        <div class="card-house__label">Te huur</div>
                    </div>
                </div>
                <div class="card-house__content">
                    <h3>Erroll Garnerstraat 113</h3>
                    <p>Utrecht &bull; &euro; 1.775 ,- p/m</p>
                    <div class="card-house__content__data">
                        <p><i class="icon icon-house"></i><span>68 m<sup>2</sup></span></p>
                    </div>
                </div>
            </div>
        </a>
        """
        r = mock_response(html)
        results = HomeResults("beumer", r)
        assert len(results.homes) == 1
        assert results[0].agency == "beumer"
        assert results[0].address == "Erroll Garnerstraat 113"
        assert results[0].city == "Utrecht"
        assert results[0].price == 1775
        assert results[0].sqm == 68
        assert results[0].url == "https://www.beumer.nl/wonen/object/erroll-garnerstraat-113-utrecht/"

    def test_filters_verhuurd(self, mock_response):
        html = """
        <a href="https://www.beumer.nl/wonen/object/x/" class="card-house">
            <div class="offer">
                <div class="card-house__label">Verhuurd</div>
                <div class="card-house__content">
                    <h3>Grifthoek 114</h3>
                    <p>Utrecht &bull; &euro; 1.995 ,- p/m</p>
                </div>
            </div>
        </a>
        """
        r = mock_response(html)
        results = HomeResults("beumer", r)
        assert len(results.homes) == 0

    def test_filters_address_without_house_number(self, mock_response):
        html = """
        <a href="https://www.beumer.nl/wonen/object/x/" class="card-house">
            <div class="offer">
                <div class="card-house__label">Te huur</div>
                <div class="card-house__content">
                    <h3>Nieuwbouwproject</h3>
                    <p>Utrecht &bull; &euro; 1.500 ,- p/m</p>
                </div>
            </div>
        </a>
        """
        r = mock_response(html)
        results = HomeResults("beumer", r)
        assert len(results.homes) == 0


class TestParseNederwoon:
    def test_basic_parsing_appends_price_when_no_house_number(self, mock_response):
        html = """
        <div class="location" data-marker-id="38288">
            <div class="col-lg-4 col-md-3 click-see-page-button">
                <h2 class="heading-sm">
                    <a class="see-page-button" href="/huurwoning/den-haag/38288/appartement-leyweg">Leyweg</a>
                </h2>
                <p class="color-medium fixed-lh">2545CG Den Haag</p>
                <p class="color-primary fixed-lh">Appartement</p>
                <ul>
                    <li>Woonoppervlakte 95 m²</li>
                    <li>3 kamers</li>
                </ul>
            </div>
            <div class="col-lg-4 col-md-3 vertical-items start-items click-see-page-button">
                <p class="heading-md text-regular color-primary">&euro; 1.850,00</p>
            </div>
        </div>
        """
        r = mock_response(html)
        results = HomeResults("nederwoon", r)
        assert len(results.homes) == 1
        assert results[0].agency == "nederwoon"
        assert results[0].address == "Leyweg [€1850]"
        assert results[0].city == "Den Haag"
        assert results[0].price == 1850
        assert results[0].sqm == 95
        assert results[0].url == "https://www.nederwoon.nl/huurwoning/den-haag/38288/appartement-leyweg"

    def test_keeps_house_number_when_present(self, mock_response):
        html = """
        <div class="location">
            <a class="see-page-button" href="/huurwoning/x/1/y">Hoofdstraat 12</a>
            <p class="color-medium fixed-lh">1011AA Amsterdam</p>
            <p class="heading-md text-regular color-primary">&euro; 1.200,00</p>
        </div>
        """
        r = mock_response(html)
        results = HomeResults("nederwoon", r)
        assert len(results.homes) == 1
        assert results[0].address == "Hoofdstraat 12"
        assert results[0].city == "Amsterdam"
        assert results[0].price == 1200


class TestParseLivresidential:
    def _card(self, path, full_address, postcode_city, price, sqm=None):
        sqm_html = f'<div class="ml-2 text-c-500">{sqm} m2</div>' if sqm is not None else ""
        return f'''
        <a class="flex flex-col" href="https://livresidential.nl{path}">
            <div class="flex-1 bg-white p-5">
                <h3 class="font-semibold text-c-800">{full_address}</h3>
                <p class="text-base text-c-500">{postcode_city}</p>
                <p class="mt-3 text-base font-medium text-c-700">{price}</p>
            </div>
            <div class="flex">{sqm_html}</div>
        </a>'''

    def _page(self, cards):
        return f'<html><body><div class="ais-Hits">{"".join(cards)}</div></body></html>'

    def test_basic_parsing(self, mock_response):
        page = self._page([self._card(
            "/huurwoningen/amsterdam/amsterdam/karspeldreef-4-c39-1101cj-amsterdam",
            "Karspeldreef 4 C39 1101CJ Amsterdam", "1101CJ Amsterdam",
            "€ 1.358 per maand (excl.)", sqm=58)])
        results = HomeResults("livresidential", mock_response(page))
        assert len(results.homes) == 1
        assert results[0].agency == "livresidential"
        assert results[0].address == "Karspeldreef 4 C39"
        assert results[0].city == "Amsterdam"
        assert results[0].price == 1358
        assert results[0].sqm == 58
        assert results[0].url == "https://livresidential.nl/huurwoningen/amsterdam/amsterdam/karspeldreef-4-c39-1101cj-amsterdam"

    def test_filters_address_without_house_number(self, mock_response):
        page = self._page([self._card(
            "/huurwoningen/utrecht/utrecht/venneperweg-2152md-utrecht",
            "Venneperweg 2152MD Utrecht", "2152MD Utrecht",
            "€ 825 per maand (excl.)")])
        results = HomeResults("livresidential", mock_response(page))
        assert len(results.homes) == 0

    def test_dedupes_repeated_listing(self, mock_response):
        card = self._card(
            "/huurwoningen/amsterdam/amsterdam/karspeldreef-4-c39-1101cj-amsterdam",
            "Karspeldreef 4 C39 1101CJ Amsterdam", "1101CJ Amsterdam",
            "€ 1.358 per maand (excl.)", sqm=58)
        results = HomeResults("livresidential", mock_response(self._page([card, card])))
        assert len(results.homes) == 1

    def test_parses_without_sqm(self, mock_response):
        page = self._page([self._card(
            "/huurwoningen/rotterdam/rotterdam/spoorsingel-70-a-3033gp-rotterdam",
            "Spoorsingel 70 A 3033GP Rotterdam", "3033GP Rotterdam",
            "€ 1.295 per maand (excl.)")])
        results = HomeResults("livresidential", mock_response(page))
        assert len(results.homes) == 1
        assert results[0].address == "Spoorsingel 70 A"
        assert results[0].sqm == -1

    def test_reads_homes_that_are_only_in_the_full_list(self, mock_response):
        base = "https://livresidential.nl/huurwoningen"
        card = self._card(
            "/huurwoningen/rotterdam/rotterdam/spoorsingel-70-a-3033gp-rotterdam",
            "Spoorsingel 70 A 3033GP Rotterdam", "3033GP Rotterdam",
            "€ 1.295 per maand (excl.)", sqm=86)
        full_list = f'''
        <details><summary>Bekijk alle beschikbare woningen (4)</summary>
            <h2>Rotterdam</h2>
            <ul>
                <li><a href="{base}/rotterdam/rotterdam/1e-kiefhoekstraat-4-a1-3073kt-rotterdam">1e Kiefhoekstraat 4 A1 3073KT Rotterdam</a>
                    <span> · 2 kamers   · 44 m2   · € 901 </span></li>
                <li><a href="{base}/rotterdam/rotterdam/spoorsingel-70-a-3033gp-rotterdam">Spoorsingel 70 A 3033GP Rotterdam</a>
                    <span> · 3 kamers   · 86 m2   · € 1.295 </span></li>
            </ul>
            <h2>Utrecht</h2>
            <ul>
                <li><a href="{base}/utrecht/utrecht/moreelsehoek-162">Moreelsehoek 162</a>
                    <span> · 1 kamers   · 48 m2   · € 1.350 </span></li>
                <li><a href="{base}/utrecht/utrecht/venneperweg">Venneperweg</a>
                    <span> · 1 kamers   · € 825 </span></li>
            </ul>
        </details>'''
        results = HomeResults("livresidential", mock_response(self._page([card]) + full_list))
        assert [(h.address, h.city, h.price, h.sqm) for h in results.homes] == [
            ("Spoorsingel 70 A", "Rotterdam", 1295, 86),
            ("1e Kiefhoekstraat 4 A1", "Rotterdam", 901, 44),
            ("Moreelsehoek 162", "Utrecht", 1350, 48),
        ]
        assert results[1].url == f"{base}/rotterdam/rotterdam/1e-kiefhoekstraat-4-a1-3073kt-rotterdam"


class TestParseHuurportaal:
    def _page(self, items):
        ld = {
            "@context": "https://schema.org",
            "@type": "SearchResultsPage",
            "mainEntity": {"@type": "ItemList", "itemListElement": items},
        }
        return f'<html><head><script type="application/ld+json">{json.dumps(ld)}</script></head><body></body></html>'

    def _item(self, street_address, locality, price, url, sqm=None, availability="https://schema.org/InStock"):
        offered = {"@type": "Apartment", "address": {"@type": "PostalAddress", "streetAddress": street_address, "addressLocality": locality}}
        if sqm is not None:
            offered["floorSize"] = {"@type": "QuantitativeValue", "value": sqm}
        return {"@type": "ListItem", "url": url, "item": {"@type": "RealEstateListing", "url": url,
                "offers": {"@type": "Offer", "availability": availability, "price": price, "priceCurrency": "EUR", "itemOffered": offered}}}

    def test_basic_parsing(self, mock_response):
        page = self._page([self._item("Asingaborg 3, 1082 SC Amsterdam, Netherlands", "Amsterdam", 2500, "https://huurportaal.nl/en/listings/x-p1", sqm=71)])
        results = HomeResults("huurportaal", mock_response(page))
        assert len(results.homes) == 1
        assert results[0].agency == "huurportaal"
        assert results[0].address == "Asingaborg 3"
        assert results[0].city == "Amsterdam"
        assert results[0].price == 2500
        assert results[0].sqm == 71
        assert results[0].url == "https://huurportaal.nl/en/listings/x-p1"

    def test_filters_unavailable(self, mock_response):
        page = self._page([self._item("Teststraat 10, 1000 AA Amsterdam, Netherlands", "Amsterdam", 1500, "https://huurportaal.nl/en/listings/x-p2", availability="https://schema.org/SoldOut")])
        results = HomeResults("huurportaal", mock_response(page))
        assert len(results.homes) == 0

    def test_filters_address_without_house_number(self, mock_response):
        page = self._page([self._item("Venneperweg, 2152 MD Nieuw-Vennep, Netherlands", "Nieuw-Vennep", 825, "https://huurportaal.nl/en/listings/x-p3")])
        results = HomeResults("huurportaal", mock_response(page))
        assert len(results.homes) == 0

    def test_dedupes_repeated_listing(self, mock_response):
        item = self._item("Asingaborg 3, 1082 SC Amsterdam, Netherlands", "Amsterdam", 2500, "https://huurportaal.nl/en/listings/x-p1", sqm=71)
        page = self._page([item, item])
        results = HomeResults("huurportaal", mock_response(page))
        assert len(results.homes) == 1


class TestParseGrunoverhuur:
    def _card(self, href, title, price, sub_address=None, sqm=None, status="Nieuw in verhuur", obj_class="object thumbnail new_forrent"):
        status_html = f'<span class="object_status"><span>{status}</span></span>' if status else ""
        sub_html = f'<span class="obj_sub_address">{sub_address}</span>' if sub_address else ""
        sqm_html = ""
        if sqm is not None:
            sqm_html = f'<span class="object_label object_sqfeet"><span><span title="Woonoppervlakte">{sqm} m²</span></span></span>'
        price_html = f'<span class="obj_price">{price}</span>' if price else ""
        return f"""
        <article class="col-xs-12 col-md-6 objectcontainer">
            <div class="{obj_class}">
                <div class="imagecontainer">
                    <a class="sys-property-link" href="{href}" title="{title}"></a>
                    {status_html}
                </div>
                <div class="datacontainer">
                    <a href="{href}">
                        <div class="object_data">
                            <div class="obj_address_container">
                                <h3 class="obj_address title">{title}</h3>
                                {sub_html}
                            </div>
                            <span class="obj_type_price">{price_html}</span>
                            <div class="object_data_labels">{sqm_html}</div>
                        </div>
                    </a>
                </div>
            </div>
        </article>
        """

    def _page(self, *cards):
        return f"<html><body><div class='object_list'>{''.join(cards)}</div></body></html>"

    def test_basic_parsing(self, mock_response):
        html = self._page(self._card(
            "/woningaanbod/huur/groningen/westersingel/19-a?take=10",
            "Te huur: 2 kamers aan de Westersingel!",
            "€ 1.135,- /mnd",
            sub_address="Smaragdstraat 23, 9743KS Groningen",
            sqm=27,
        ))
        results = HomeResults("grunoverhuur", mock_response(html))
        assert len(results.homes) == 1
        assert results[0].agency == "grunoverhuur"
        assert results[0].address == "Smaragdstraat 23"
        assert results[0].city == "Groningen"
        assert results[0].price == 1135
        assert results[0].sqm == 27
        assert results[0].url == "https://www.grunoverhuur.nl/woningaanbod/huur/groningen/westersingel/19-a"

    def test_falls_back_to_title_address(self, mock_response):
        # Some cards omit the sub-address and carry it in the title behind a "Te huur:" prefix.
        html = self._page(self._card(
            "/woningaanbod/huur/groningen/siriusstraat/51?take=10",
            "Te huur: Siriusstraat 51, 9742KV Groningen",
            "€ 740,- /mnd",
            sqm=16,
        ))
        results = HomeResults("grunoverhuur", mock_response(html))
        assert len(results.homes) == 1
        assert results[0].address == "Siriusstraat 51"
        assert results[0].city == "Groningen"

    def test_filters_unavailable_status(self, mock_response):
        html = self._page(self._card(
            "/woningaanbod/huur/groningen/teststraat/10?take=10",
            "Te huur: Teststraat 10",
            "€ 1.000,- /mnd",
            sub_address="Teststraat 10, 1000 AA Amsterdam",
            status="Verhuurd",
        ))
        results = HomeResults("grunoverhuur", mock_response(html))
        assert len(results.homes) == 0

    def test_filters_address_without_house_number(self, mock_response):
        html = self._page(self._card(
            "/woningaanbod/huur/groningen/nieuwbouwproject?take=10",
            "Te huur: Nieuwbouwproject Centrum",
            "€ 950,- /mnd",
            sub_address="Nieuwbouwproject Centrum, 9700 AA Groningen",
        ))
        results = HomeResults("grunoverhuur", mock_response(html))
        assert len(results.homes) == 0

    def test_skips_listing_without_price(self, mock_response):
        html = self._page(self._card(
            "/woningaanbod/huur/groningen/prijsloos/1?take=10",
            "Te huur: Prijsloos 1",
            "",
            sub_address="Prijsloos 1, 9700 AA Groningen",
        ))
        results = HomeResults("grunoverhuur", mock_response(html))
        assert len(results.homes) == 0


class TestParseMaxxhuren:
    def test_basic_parsing(self, mock_response):
        html = """
        <a id="object-23478" href="/objects/ads/view/id-23478/" class="object w-inline-block">
            <div class="object-beschikbaar">Nieuw - Beschikbaar</div>
            <div class="text-block-34">Grote Markt  2</div>
            <div class="plaatsnaam-object">Groningen</div>
            <div class="huurprijs-object">€1.350,00 per maand</div>
            <div class="oppervlak-object">40m²</div>
        </a>
        """
        r = mock_response(html)
        results = HomeResults("maxxhuren", r)
        assert len(results.homes) == 1
        assert results[0].agency == "maxxhuren"
        assert results[0].address == "Grote Markt 2"
        assert results[0].city == "Groningen"
        assert results[0].price == 1350
        assert results[0].sqm == 40
        assert results[0].url == "https://maxxhuren.nl/objects/ads/view/id-23478/"

    def test_filters_unavailable_status(self, mock_response):
        html = """
        <a id="object-1" href="/objects/ads/view/id-1/" class="object w-inline-block">
            <div class="object-beschikbaar">Verhuurd onder voorbehoud</div>
            <div class="text-block-34">Teststraat 10</div>
            <div class="plaatsnaam-object">Amsterdam</div>
            <div class="huurprijs-object">€1.000,00 per maand</div>
        </a>
        """
        r = mock_response(html)
        results = HomeResults("maxxhuren", r)
        assert len(results.homes) == 0

    def test_filters_address_without_house_number(self, mock_response):
        html = """
        <a id="object-2" href="/objects/ads/view/id-2/" class="object w-inline-block">
            <div class="object-beschikbaar">Beschikbaar</div>
            <div class="text-block-34">Nieuwbouwproject Centrum</div>
            <div class="plaatsnaam-object">Utrecht</div>
            <div class="huurprijs-object">€950,00 per maand</div>
        </a>
        """
        r = mock_response(html)
        results = HomeResults("maxxhuren", r)
        assert len(results.homes) == 0


class TestParseYourhouse:
    def _card(self, status, heading, price, sqm="", kind="huur", city_slug="utrecht", slug="koekoekstraat/35-e"):
        sqm_html = f'<span class="object_label object_sqfeet"><i class="fa fa-arrows-alt"></i><span><span title="Woonoppervlakte">{sqm}</span></span></span>' if sqm else ""
        return f"""
        <article class="col-xs-12 col-md-6 objectcontainer">
            <div class="object thumbnail">
                <div class="sys-image-container img-container">
                    <a class="sys-property-link" href="/woningaanbod/{kind}/{city_slug}/{slug}?take=50" title="{heading}"></a>
                </div>
                <span class="object_status"><span>{status}</span></span>
                <div class="datacontainer">
                    <a href="/woningaanbod/{kind}/{city_slug}/{slug}?take=50">
                        <div class="object_data">
                            <div class="obj_address_container"><h3 class="obj_address">{heading}</h3></div>
                            <span class="obj_type_price"><span class="obj_price">{price}</span></span>
                            <div class="object_data_labels">{sqm_html}</div>
                        </div>
                    </a>
                </div>
            </div>
        </article>
        """

    def test_basic_parsing(self, mock_response):
        r = mock_response(self._card("Nieuw in verhuur", "Te huur: Koekoekstraat 35E, 3514CT Utrecht", "€ 946,- /mnd", sqm="20 m²"))
        results = HomeResults("yourhouse", r)
        assert len(results.homes) == 1
        assert results[0].agency == "yourhouse"
        assert results[0].address == "Koekoekstraat 35E"
        assert results[0].city == "Utrecht"
        assert results[0].price == 946
        assert results[0].sqm == 20
        assert results[0].url == "https://your-house.nl/woningaanbod/huur/utrecht/koekoekstraat/35-e"

    def test_sqm_absent(self, mock_response):
        r = mock_response(self._card("Nieuw in verhuur", "Te huur: Koekoekstraat 35E, 3514CT Utrecht", "€ 946,- /mnd"))
        results = HomeResults("yourhouse", r)
        assert len(results.homes) == 1
        assert results[0].sqm == -1

    def test_price_with_cents(self, mock_response):
        r = mock_response(self._card("Nieuw in verhuur", "Te huur: C. van Maasdijkstraat 78-3, 3555VP Utrecht", "€ 727,34 /mnd"))
        results = HomeResults("yourhouse", r)
        assert len(results.homes) == 1
        assert results[0].price == 727

    def test_parses_thousands_separator(self, mock_response):
        r = mock_response(self._card("Nieuw in verhuur", "Te huur: Albatrosstraat 32, 3582EX Utrecht", "€ 2.095,- /mnd"))
        results = HomeResults("yourhouse", r)
        assert len(results.homes) == 1
        assert results[0].price == 2095

    def test_filters_rented(self, mock_response):
        r = mock_response(self._card("Verhuurd", "Verhuurd: Koekoekstraat 35E, 3514CT Utrecht", "€ 946,- /mnd"))
        results = HomeResults("yourhouse", r)
        assert len(results.homes) == 0

    def test_filters_under_option(self, mock_response):
        r = mock_response(self._card("Onder optie", "Onder optie: Van Weerden Poelmanlaan 60-1, 3527KP Utrecht", "€ 620,- /mnd"))
        results = HomeResults("yourhouse", r)
        assert len(results.homes) == 0

    def test_filters_koop(self, mock_response):
        r = mock_response(self._card("Nieuw", "Te koop: Pieter Nieuwlandstraat 86, 3514HL Utrecht", "€ 450.000,- k.k.", kind="koop"))
        results = HomeResults("yourhouse", r)
        assert len(results.homes) == 0

    def test_filters_address_without_house_number(self, mock_response):
        r = mock_response(self._card("Nieuw in verhuur", "Te huur: Nieuwbouwproject Centrum, 3514CT Utrecht", "€ 946,- /mnd"))
        results = HomeResults("yourhouse", r)
        assert len(results.homes) == 0


class TestParseAthome:
    def _listing(self, street="Honingerdijk", city="Rotterdam", price="2850,00",
                 status="Actief", status_en="Active", area=141,
                 url="https://www.athomevastgoed.nl/woningaanbod/huren-appartement-rotterdam-honingerdijk-te-huur-5462"):
        return {
            "street": street,
            "ah_price": price,
            "area": area,
            "url": url,
            "location": {"name": city},
            "status": {"value": status, "value_lang": {"en": status_en, "nl": status}},
        }

    def _page(self, listings):
        payload = {"current_page": 1, "data": listings, "last_page": 1, "total": len(listings)}
        return "<html><body><script>store.commit('SET_PROPERTIES_COLLECTION', " + json.dumps(payload) + ");</script></body></html>"

    def test_basic_parsing(self, mock_response):
        r = mock_response(self._page([self._listing()]))
        results = HomeResults("athome", r)
        assert len(results.homes) == 1
        assert results[0].agency == "athome"
        # No house number is ever listed; price is appended for uniqueness.
        assert results[0].address == "Honingerdijk [€2850]"
        assert results[0].city == "Rotterdam"
        assert results[0].price == 2850
        assert results[0].sqm == 141
        assert results[0].url == "https://www.athomevastgoed.nl/woningaanbod/huren-appartement-rotterdam-honingerdijk-te-huur-5462"

    def test_parses_decimal_price(self, mock_response):
        r = mock_response(self._page([self._listing(street="Sternstraat", price="807,50")]))
        results = HomeResults("athome", r)
        assert len(results.homes) == 1
        assert results[0].price == 807
        assert results[0].address == "Sternstraat [€807]"

    def test_filters_rented(self, mock_response):
        r = mock_response(self._page([self._listing(status="Verhuurd", status_en="Rented")]))
        results = HomeResults("athome", r)
        assert len(results.homes) == 0

    def test_skips_missing_street(self, mock_response):
        r = mock_response(self._page([self._listing(street="")]))
        results = HomeResults("athome", r)
        assert len(results.homes) == 0

    def test_skips_zero_price(self, mock_response):
        r = mock_response(self._page([self._listing(price="0,00")]))
        results = HomeResults("athome", r)
        assert len(results.homes) == 0

    def test_resolves_relative_url(self, mock_response):
        r = mock_response(self._page([self._listing(url="/woningaanbod/huren-studio-rotterdam-foo")]))
        results = HomeResults("athome", r)
        assert len(results.homes) == 1
        assert results[0].url == "https://www.athomevastgoed.nl/woningaanbod/huren-studio-rotterdam-foo"

    def test_no_blob_returns_empty(self, mock_response):
        r = mock_response("<html><body>no listings here</body></html>")
        results = HomeResults("athome", r)
        assert len(results.homes) == 0


class TestParseInterhouse:
    def _card(self, address="Westerdok", city="Amsterdam",
              url="https://interhouse.nl/vastgoed/huur/amsterdam/appartement/westerdok/",
              type_label="Appartement Te huur", price="€ 2.750 p/mnd Exclusief voorzieningen",
              availability="Beschikbaar", area="Ca. 115 m<sup>2</sup>"):
        return f"""
        <a href="{url}" class="c-result-item building-result">
            <div class="c-result-item__content">
                <h3 class="c-result-item__title">
                    <span class="c-result-item__title-type">{type_label}</span>
                    <span class="c-result-item__title-address">{address}</span>
                </h3>
                <p class="c-result-item__location-label">{city}</p>
                <div class="c-result-item__data-table">
                    <div class="c-result-item__data-table-item">{availability}</div>
                    <div class="c-result-item__data-table-item">{area}</div>
                </div>
                <div class="c-result-item__price">{price}</div>
            </div>
        </a>
        """

    def _page(self, cards):
        return "<html><body><ul>" + "".join(cards) + "</ul></body></html>"

    def test_basic_parsing(self, mock_response):
        r = mock_response(self._page([self._card()]))
        results = HomeResults("interhouse", r)
        assert len(results.homes) == 1
        assert results[0].agency == "interhouse"
        # No house number is ever listed; price is appended for uniqueness.
        assert results[0].address == "Westerdok [€2750]"
        assert results[0].city == "Amsterdam"
        assert results[0].price == 2750
        assert results[0].sqm == 115
        assert results[0].url == "https://interhouse.nl/vastgoed/huur/amsterdam/appartement/westerdok/"

    def test_filters_koop_by_url(self, mock_response):
        # For-sale listings share the markup but live under /vastgoed/koop/.
        card = self._card(
            url="https://interhouse.nl/vastgoed/koop/amsterdam/appartement/koopstraat/",
            price="€ 400.000 k.k.",
        )
        r = mock_response(self._page([card]))
        results = HomeResults("interhouse", r)
        assert len(results.homes) == 0

    def test_filters_rented(self, mock_response):
        r = mock_response(self._page([self._card(availability="Verhuurd o.v.")]))
        results = HomeResults("interhouse", r)
        assert len(results.homes) == 0

    def test_parses_price_without_notes(self, mock_response):
        r = mock_response(self._page([self._card(address="Kajuit", price="€ 940 p/mnd")]))
        results = HomeResults("interhouse", r)
        assert len(results.homes) == 1
        assert results[0].price == 940
        assert results[0].address == "Kajuit [€940]"

    def test_skips_price_without_amount(self, mock_response):
        r = mock_response(self._page([self._card(price="Prijs op aanvraag")]))
        results = HomeResults("interhouse", r)
        assert len(results.homes) == 0

    def test_missing_sqm_is_unset(self, mock_response):
        r = mock_response(self._page([self._card(area="")]))
        results = HomeResults("interhouse", r)
        assert len(results.homes) == 1
        assert results[0].sqm == -1

    def test_no_cards_returns_empty(self, mock_response):
        r = mock_response("<html><body>no listings here</body></html>")
        results = HomeResults("interhouse", r)
        assert len(results.homes) == 0


class TestParseWoonstadRotterdam:
    def _item(self, street="Kogelvangerstraat", number=100, houseletter="", addition="",
              city="ROTTERDAM", price=1569.0, state="Beschikbaar", surface=106,
              slug="6a7482ac080773b68e049f86-kogelvangerstraat-100"):
        return {
            "name": f"{street} {number}{houseletter} ",
            "typeLabel": "Vrijesectorhuur",
            "webSettings": {"url": slug},
            "rentInfo": {"price": price},
            "state": {"name": state},
            "unit": {
                "address": {
                    "street": street, "number": number, "houseletter": houseletter,
                    "addition": addition, "zipcode": "3014 ZP", "city": city,
                },
                "propertySpecification": {"surface": surface},
            },
        }

    def _project(self):
        # New-build project types carry no unit/address
        return {
            "name": "Type A.1.1 Duivenvoordestraat",
            "typeLabel": "Vrijesectorhuur",
            "projectName": "Duivenvoordestraat",
            "price": 1200,
            "webSettings": {"url": "6a95628e1e08df096afe9985-a11"},
            "state": {"name": "Inschrijving open"},
        }

    def test_basic_parsing(self, mock_response):
        r = mock_response({"items": [self._item()]})
        results = HomeResults("woonstadrotterdam", r)
        assert len(results.homes) == 1
        home = results[0]
        assert home.agency == "woonstadrotterdam"
        assert home.address == "Kogelvangerstraat 100"
        assert home.city == "Rotterdam"
        assert home.price == 1569
        assert home.sqm == 106
        assert home.url == "https://www.woonstadrotterdam.nl/aanbod/vrije-sector-huurwoning/6a7482ac080773b68e049f86-kogelvangerstraat-100"

    def test_houseletter_and_addition(self, mock_response):
        r = mock_response({"items": [
            self._item(street="Rusthoflaan", number=3, houseletter="A"),
            self._item(street="Paradijslaan", number=6, addition="D"),
        ]})
        results = HomeResults("woonstadrotterdam", r)
        assert [h.address for h in results.homes] == ["Rusthoflaan 3A", "Paradijslaan 6 D"]

    def test_decimal_price_truncated(self, mock_response):
        r = mock_response({"items": [self._item(price=1097.61)]})
        results = HomeResults("woonstadrotterdam", r)
        assert results[0].price == 1097

    def test_keeps_binnenkort_beschikbaar(self, mock_response):
        r = mock_response({"items": [self._item(state="Binnenkort beschikbaar")]})
        results = HomeResults("woonstadrotterdam", r)
        assert len(results.homes) == 1

    def test_filters_closed_and_rented(self, mock_response):
        r = mock_response({"items": [
            self._item(state="Reacties gesloten"),
            self._item(state="Verhuurd"),
            self._item(state="Onder optie"),
        ]})
        results = HomeResults("woonstadrotterdam", r)
        assert len(results.homes) == 0

    def test_filters_projects_without_address(self, mock_response):
        r = mock_response({"items": [self._project(), self._item()]})
        results = HomeResults("woonstadrotterdam", r)
        assert len(results.homes) == 1
        assert results[0].address == "Kogelvangerstraat 100"

    def test_skips_missing_price(self, mock_response):
        r = mock_response({"items": [self._item(price=None), self._item(price=0)]})
        results = HomeResults("woonstadrotterdam", r)
        assert len(results.homes) == 0

    def test_missing_surface_is_unset(self, mock_response):
        r = mock_response({"items": [self._item(surface=0)]})
        results = HomeResults("woonstadrotterdam", r)
        assert results[0].sqm == -1

    def test_empty_items(self, mock_response):
        r = mock_response({"items": []})
        results = HomeResults("woonstadrotterdam", r)
        assert len(results.homes) == 0


class TestParseHousingAnywhere:
    def _hit(self, street="Slotlaan", city="Capelle aan den IJssel", price=325,
             property_type="PRIVATE_ROOM", size=13, searchable=True,
             path="/room/ut1742575/nl/Capelle aan den IJssel/slotlaan"):
        return {
            "street": street, "city": city, "country": "Netherlands", "countryCode": "nl",
            "priceEUR": price, "price": price, "currency": "EUR", "priceType": "flat",
            "propertyType": property_type, "propertySize": size,
            "isSearchable": searchable, "path": path,
        }

    def test_basic_parsing(self, mock_response):
        r = mock_response({"hits": [self._hit()], "nbHits": 1})
        results = HomeResults("housinganywhere", r)
        assert len(results.homes) == 1
        home = results[0]
        assert home.agency == "housinganywhere"
        # Only the street is published, so the price is appended for uniqueness
        assert home.address == "Slotlaan [€325]"
        assert home.city == "Capelle aan den IJssel"
        assert home.price == 325
        assert home.sqm == 13
        # Paths contain spaces and must be URL-encoded
        assert home.url == "https://housinganywhere.com/room/ut1742575/nl/Capelle%20aan%20den%20IJssel/slotlaan"

    def test_keeps_all_property_types(self, mock_response):
        hits = [
            self._hit(street=f"Straat{i}", property_type=t)
            for i, t in enumerate(["APARTMENT", "PRIVATE_ROOM", "SHARED_ROOM", "STUDIO", "HOUSE", "BUILDING"])
        ]
        r = mock_response({"hits": hits})
        results = HomeResults("housinganywhere", r)
        assert len(results.homes) == 6

    def test_street_with_number_not_suffixed(self, mock_response):
        r = mock_response({"hits": [self._hit(street="1e Middellandstraat", city="Rotterdam")]})
        results = HomeResults("housinganywhere", r)
        assert results[0].address == "1e Middellandstraat"

    def test_normalizes_english_city(self, mock_response):
        r = mock_response({"hits": [self._hit(city="The Hague")]})
        results = HomeResults("housinganywhere", r)
        assert results[0].city == "Den Haag"

    def test_filters_unsearchable(self, mock_response):
        r = mock_response({"hits": [self._hit(searchable=False)]})
        results = HomeResults("housinganywhere", r)
        assert len(results.homes) == 0

    def test_skips_missing_fields(self, mock_response):
        r = mock_response({"hits": [
            self._hit(street=""),
            self._hit(path=None),
            self._hit(price=None),
            self._hit(price=0),
        ]})
        results = HomeResults("housinganywhere", r)
        assert len(results.homes) == 0

    def test_missing_size_is_unset(self, mock_response):
        r = mock_response({"hits": [self._hit(size=None), self._hit(street="Other", size=0)]})
        results = HomeResults("housinganywhere", r)
        assert [h.sqm for h in results.homes] == [-1, -1]

    def test_empty_hits(self, mock_response):
        r = mock_response({"hits": [], "nbHits": 0})
        results = HomeResults("housinganywhere", r)
        assert len(results.homes) == 0


class TestParseKamernet:
    def _listing(self, listing_id=2408486, street="Chassestraat", street_slug="chassestraat",
                 city="Amsterdam", city_slug="amsterdam", listing_type=2, price=2950, surface=58):
        return {
            "listingId": listing_id, "street": street, "streetSlug": street_slug,
            "city": city, "citySlug": city_slug, "listingType": listing_type,
            "totalRentalPrice": price, "surfaceArea": surface, "utilitiesIncluded": False,
            "isTopAdvert": False,
        }

    def _page(self, listings, top_ads=None):
        data = {"props": {"pageProps": {"targetPageProps": {"findListingsResponse": {
            "listings": listings, "topAdListings": top_ads or [], "total": len(listings),
        }}}}}
        return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script></html>'

    def test_basic_parsing(self, mock_response):
        r = mock_response(self._page([self._listing()]))
        results = HomeResults("kamernet", r)
        assert len(results.homes) == 1
        home = results[0]
        assert home.agency == "kamernet"
        # Only the street is published, so the price is appended for uniqueness
        assert home.address == "Chassestraat [€2950]"
        assert home.city == "Amsterdam"
        assert home.price == 2950
        assert home.sqm == 58
        assert home.url == "https://kamernet.nl/huren/appartement-amsterdam/chassestraat/appartement-2408486"

    def test_url_slug_per_listing_type(self, mock_response):
        listings = [
            self._listing(listing_id=1, street="A", listing_type=1),
            self._listing(listing_id=2, street="B", listing_type=4),
            self._listing(listing_id=3, street="C", listing_type=8),
            self._listing(listing_id=4, street="D", listing_type=16),
        ]
        r = mock_response(self._page(listings))
        urls = [h.url for h in HomeResults("kamernet", r).homes]
        assert urls == [
            "https://kamernet.nl/huren/kamer-amsterdam/chassestraat/kamer-1",
            "https://kamernet.nl/huren/studio-amsterdam/chassestraat/studio-2",
            "https://kamernet.nl/huren/anti-kraak-amsterdam/chassestraat/anti-kraak-3",
            "https://kamernet.nl/huren/studentenwoning-amsterdam/chassestraat/studentenwoning-4",
        ]

    def test_skips_unknown_listing_type(self, mock_response):
        r = mock_response(self._page([self._listing(listing_type=99)]))
        assert len(HomeResults("kamernet", r).homes) == 0

    def test_ignores_top_ads(self, mock_response):
        # Promoted listings are not part of the newest-first results
        r = mock_response(self._page([], top_ads=[self._listing()]))
        assert len(HomeResults("kamernet", r).homes) == 0

    def test_street_with_number_not_suffixed(self, mock_response):
        r = mock_response(self._page([self._listing(street="1e Jan Steenstraat")]))
        assert HomeResults("kamernet", r)[0].address == "1e Jan Steenstraat"

    def test_skips_missing_fields(self, mock_response):
        r = mock_response(self._page([
            self._listing(street=""),
            self._listing(street_slug=None),
            self._listing(price=None),
            self._listing(price=0),
        ]))
        assert len(HomeResults("kamernet", r).homes) == 0

    def test_missing_surface_is_unset(self, mock_response):
        r = mock_response(self._page([self._listing(surface=None)]))
        assert HomeResults("kamernet", r)[0].sqm == -1

    def test_no_next_data(self, mock_response):
        r = mock_response("<html><body>nothing</body></html>")
        assert len(HomeResults("kamernet", r).homes) == 0

    def test_null_listings(self, mock_response):
        data = {"props": {"pageProps": {"targetPageProps": {"findListingsResponse": {"listings": None}}}}}
        r = mock_response(f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script></html>')
        assert len(HomeResults("kamernet", r).homes) == 0



class TestParseMfvastgoed:
    def _card(self, heading, price="€ 2.150,- /mnd", sqm="102 m²", kind="huur", slug="breda/isabellastraat/53", rented=False):
        sqm_html = f'<span class="object_label object_sqfeet"><span><span title="Woonoppervlakte">{sqm}</span></span></span>' if sqm else ""
        price_html = f'<span class="object_price">{price}</span>' if price else ""
        return f"""
        <div class="object clearfix{' rented' if rented else ''}">
            <a class="sys-property-link object_header" href="/woningaanbod/{kind}/{slug}?forsaleorrent=1&amp;iscustom=true&amp;take=50">
                <ul><li><h2>{heading}</h2></li></ul>
            </a>
            <a class="sys-property-link object_data" href="/woningaanbod/{kind}/{slug}?forsaleorrent=1&amp;iscustom=true&amp;take=50">
                {price_html}
                <div class="object_data_labels">
                    <span class="object_label object_rooms" title="Aantal kamers"><span>4</span></span>
                    {sqm_html}
                </div>
            </a>
        </div>
        """

    def test_basic_parsing(self, mock_response):
        r = mock_response(self._card("Te huur: Isabellastraat 53, 4811JZ Breda"))
        results = HomeResults("mfvastgoed", r)
        assert len(results.homes) == 1
        home = results[0]
        assert home.agency == "mfvastgoed"
        assert home.address == "Isabellastraat 53"
        assert home.city == "Breda"
        assert home.price == 2150
        assert home.sqm == 102
        assert home.url == "https://www.mfvastgoed.nl/woningaanbod/huur/breda/isabellastraat/53"

    def test_skips_rented(self, mock_response):
        r = mock_response(self._card("Verhuurd: Boschstraat 57b11, 4811GC Breda", rented=True))
        assert len(HomeResults("mfvastgoed", r).homes) == 0

    def test_skips_other_statuses(self, mock_response):
        r = mock_response(self._card("Onder optie: Boschstraat 57b11, 4811GC Breda"))
        assert len(HomeResults("mfvastgoed", r).homes) == 0

    def test_skips_sale(self, mock_response):
        r = mock_response(self._card("Te koop: Esserstraat 28, 4812AB Breda", kind="koop", slug="breda/esserstraat/28"))
        assert len(HomeResults("mfvastgoed", r).homes) == 0

    def test_postcode_with_space(self, mock_response):
        r = mock_response(self._card("Te huur: Sint Bavostraat 19B, 4891 CG Rijsbergen"))
        assert HomeResults("mfvastgoed", r)[0].city == "Rijsbergen"

    def test_missing_sqm_is_unset(self, mock_response):
        r = mock_response(self._card("Te huur: Isabellastraat 53, 4811JZ Breda", sqm=""))
        assert HomeResults("mfvastgoed", r)[0].sqm == -1

    def test_mixed_page(self, mock_response):
        r = mock_response(
            self._card("Verhuurd: Boschstraat 57b11, 4811GC Breda", rented=True)
            + self._card("Te huur: Isabellastraat 53, 4811JZ Breda")
        )
        results = HomeResults("mfvastgoed", r)
        assert [h.address for h in results.homes] == ["Isabellastraat 53"]

    def test_all_available_listings_malformed_raises(self, mock_response):
        r = mock_response(self._card("Te huur: Isabellastraat 53, 4811JZ Breda", price=""))
        with pytest.raises(ValueError):
            HomeResults("mfvastgoed", r)

    def test_empty_page(self, mock_response):
        r = mock_response("<html><body>Geen aanbod</body></html>")
        assert len(HomeResults("mfvastgoed", r).homes) == 0


class TestParseHousehunting:
    def _card(self, street="Ernst Casimirstraat", city="Waalre", price="€1975,-", badge="for-rent_nl.png",
              label="", slug="69c354af-2594-42a5-9864-e1cf21b316bc-ernst-casimirstraat-waalre", office_city="Eindhoven"):
        url = f"https://househunting.nl/woningaanbod/{slug}/"
        label_html = f'<div class="location_lable">{label}</div>' if label else ""
        return f"""
        <li class="location" onClick="window.open('{url}', '_blank');">
            <a href="{url}" title="{street}"><img class="location_image" src="x.jpg"></a>
            <div class="location_info_container">
                <div class="location_address">
                    <h3 class="location_street">{street}</h3>
                    <p class="location_city">{city}</p>
                </div>
                <p class="location_price">{price}</p>
                <p class="price_per">/mnd</p>
                <div class="location_office">
                    <p>HouseHunting {office_city}</p>
                    <p class="location_city" style="display:none;">{office_city}</p>
                </div>
            </div>
            <div class="type_badge"><img src="https://househunting.nl/wp-content/themes/househunting/img/price-label/{badge}" alt=""></div>
            {label_html}
        </li>
        """

    def _page(self, *cards):
        return f'<div class="results"><ul class="locations">{"".join(cards)}</ul></div>'

    def test_basic_parsing(self, mock_response):
        r = mock_response(self._page(self._card()))
        results = HomeResults("househunting", r)
        assert len(results.homes) == 1
        home = results[0]
        assert home.agency == "househunting"
        # Only the street is published, so the price is appended for uniqueness
        assert home.address == "Ernst Casimirstraat [€1975]"
        # Not the hidden office city
        assert home.city == "Waalre"
        assert home.price == 1975
        assert home.sqm == -1
        assert home.url == "https://househunting.nl/woningaanbod/69c354af-2594-42a5-9864-e1cf21b316bc-ernst-casimirstraat-waalre/"

    def test_skips_for_sale(self, mock_response):
        r = mock_response(self._page(self._card(price="€519000,-", badge="for-sale_nl.png")))
        assert len(HomeResults("househunting", r).homes) == 0

    def test_skips_rented(self, mock_response):
        r = mock_response(self._page(
            self._card(label="Verhuurd"),
            self._card(label="Verhuurd onder voorbehoud"),
        ))
        assert len(HomeResults("househunting", r).homes) == 0

    def test_keeps_promo_labels(self, mock_response):
        r = mock_response(self._page(
            self._card(label="Nieuw", street="A"),
            self._card(label="Tophuis", street="B"),
            self._card(label="Aanbevolen", street="C"),
        ))
        assert len(HomeResults("househunting", r).homes) == 3

    def test_skips_placeholder_price(self, mock_response):
        r = mock_response(self._page(self._card(price="€1,-")))
        assert len(HomeResults("househunting", r).homes) == 0

    def test_thousands_separator(self, mock_response):
        r = mock_response(self._page(self._card(price="€1.975,-")))
        assert HomeResults("househunting", r)[0].price == 1975

    def test_city_normalized(self, mock_response):
        r = mock_response(self._page(self._card(city="'s-Hertogenbosch")))
        assert HomeResults("househunting", r)[0].city == "Den Bosch"

    def test_street_with_number_not_suffixed(self, mock_response):
        r = mock_response(self._page(self._card(street="1e Jan Steenstraat")))
        assert HomeResults("househunting", r)[0].address == "1e Jan Steenstraat"

    def test_all_listings_malformed_raises(self, mock_response):
        r = mock_response(self._page(self._card(price="Prijs op aanvraag")))
        with pytest.raises(ValueError):
            HomeResults("househunting", r)

    def test_empty_page(self, mock_response):
        r = mock_response("<html><body>Geen resultaten</body></html>")
        assert len(HomeResults("househunting", r).homes) == 0

class TestParseEasylease:
    def test_basic_parsing(self, mock_response):
        data = {
            "name": "EAZLEE",
            "values": [
                {
                    "data": {
                        "forrent": True,
                        "status": "Te huur",
                        "locality": {
                            "street": "Graafseweg",
                            "city": "Den Bosch",
                            "number": "26",
                            "addition": ""
                        },
                        "label": "Nieuw",
                        "price": 595,
                        "surface": 20
                    },
                    "page_item_url": "den-bosch-graafseweg-H104920346"
                }
            ]
        }
        r = mock_response(data)
        results = HomeResults("easylease", r)
        assert len(results.homes) == 1
        assert results[0].address == "Graafseweg 26"
        assert results[0].city == "Den Bosch"
        assert results[0].url == "https://www.easyleasewonen.nl/woning/den-bosch-graafseweg-H104920346"
        assert results[0].price == 595
        assert results[0].sqm == 20

    def test_filters_verhuurd(self, mock_response):
        data = {
            "name": "EAZLEE",
            "values": [
                {
                    "data": {
                        "forrent": True,
                        "status": "Verhuurd (onder voorbehoud)",
                        "locality": {
                            "street": "Karrenstraat",
                            "city": "Den Bosch",
                            "number": "44",
                            "addition": "A"
                        },
                        "label": "Verhuurd (onder voorbehoud)",
                        "price": 864,
                        "surface": 55
                    },
                    "page_item_url": "den-bosch-karrenstraat-H104920008"
                }
            ]
        }
        r = mock_response(data)
        results = HomeResults("easylease", r)
        assert len(results.homes) == 0


def hefwonen_listing(**kw):
    listing = {
        "slug": "briggemandreef-71",
        "status": {"label": "Beschikbaar", "code": "available"},
        "address": {"street": "Briggemandreef", "house_number": "71", "house_number_extension": "",
                    "location": "Rockanje"},
        "handover": {"price": 1030},
        "characteristic": {"living_area": 72},
    }
    listing.update(kw)
    return listing


class TestParseHefwonen:
    def test_basic_parsing(self, mock_response):
        results = HomeResults("hefwonen", mock_response([hefwonen_listing()]))
        assert len(results.homes) == 1
        assert results[0].agency == "hefwonen"
        assert results[0].address == "Briggemandreef 71"
        assert results[0].city == "Rockanje"
        assert results[0].price == 1030
        assert results[0].sqm == 72
        assert results[0].url == "https://huuraanbod.hefwonen.nl/huuraanbod/briggemandreef-71"

    def test_empty_feed(self, mock_response):
        assert len(HomeResults("hefwonen", mock_response([])).homes) == 0

    def test_filters_under_option(self, mock_response):
        data = [
            hefwonen_listing(status={"label": "Onder optie", "code": "unavailable"}),
            hefwonen_listing(),
        ]
        assert len(HomeResults("hefwonen", mock_response(data)).homes) == 1

    def test_house_number_extension_not_duplicated(self, mock_response):
        address = {"street": "Oldegaarde", "house_number": "270D", "house_number_extension": "D",
                   "location": "ROTTERDAM"}
        results = HomeResults("hefwonen", mock_response([hefwonen_listing(address=address)]))
        assert results[0].address == "Oldegaarde 270D"
        assert results[0].city == "Rotterdam"

    def test_missing_sqm(self, mock_response):
        data = [hefwonen_listing(characteristic={"living_area": None})]
        assert HomeResults("hefwonen", mock_response(data))[0].sqm == -1

    def test_skips_missing_house_number(self, mock_response):
        address = {"street": "Laan", "house_number": "", "location": "Rotterdam"}
        assert len(HomeResults("hefwonen", mock_response([hefwonen_listing(address=address)])).homes) == 0

    def test_bad_listing_does_not_drop_others(self, mock_response):
        data = [hefwonen_listing(handover={"price": None}), hefwonen_listing()]
        assert len(HomeResults("hefwonen", mock_response(data)).homes) == 1

    def test_all_listings_bad_raises(self, mock_response):
        with pytest.raises(ValueError, match="malformed"):
            HomeResults("hefwonen", mock_response([hefwonen_listing(handover={"price": None})]))
