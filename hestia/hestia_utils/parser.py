import re
import csv
import json
import chompjs
import logging
import requests
from urllib import parse
from contextlib import contextmanager
from bs4 import BeautifulSoup, NavigableString


class Home:
    def __init__(self, address: str = '', city: str = '', url: str = '', agency: str = '', price: int = -1, sqm: int = -1):
        self.address = address
        self.city = city
        self.url = url
        self.agency = agency
        self.price = price
        self.sqm = sqm
        
    def __repr__(self) -> str:
        return str(self)
        
    def __str__(self) -> str:
        return f"{self.address}, {self.city} ({self.agency.title()})"
        
    def __eq__(self, other) -> bool:
        if self.address.lower() == other.address.lower():
            if self.city.lower() == other.city.lower():
                return True
        return False
    
    @property
    def address(self) -> str:
        return self._address
        
    @address.setter
    def address(self, address: str) -> None:
        self._address = address

    @property
    def city(self) -> str:
        return self._parsed_city
        
    @city.setter
    def city(self, city: str) -> None:
        # Strip the trailing province if present
        if re.search(r" \([a-zA-Z]{2}\)$", city):
            city = ' '.join(city.split(' ')[:-1])
    
        # Handle cities with two names and other edge cases
        if city.lower() in ["'s-gravenhage", "s-gravenhage"]:
            city = "Den Haag"
        elif city.lower() in ["'s-hertogenbosch", "s-hertogenbosch"]:
            city = "Den Bosch"
        elif city.lower() in ["alphen aan den rijn", "alphen a/d rijn"]:
            city = "Alphen aan den Rijn"
        elif city.lower() in ["koog aan de zaan", "koog a/d zaan"]:
            city = "Koog aan de Zaan"
        elif city.lower() in ["capelle aan den ijssel", "capelle a/d ijssel"]:
            city = "Capelle aan den IJssel"
        elif city.lower() in ["berkel-enschot", "berkel enschot"]:
            city = "Berkel-Enschot"
        elif city.lower() in ["oud-beijerland", "oud beijerland"]:
            city = "Oud-Beijerland"
        elif city.lower() in ["etten-leur", "etten leur"]:
            city = "Etten-Leur"
        elif city.lower() in ["nieuw vennep", "nieuw-vennep"]:
            city = "Nieuw-Vennep"
        elif city.lower() == "son en breugel":
            city = "Son en Breugel"
        elif city.lower() == "bergen op zoom":
            city = "Bergen op Zoom"
        elif city.lower() == "berkel en rodenrijs":
            city = "Berkel en Rodenrijs"
        elif city.lower() == "wijk bij duurstede":
            city = "Wijk bij Duurstede"
        elif city.lower() == "hoogvliet rotterdam":
            city = "Hoogvliet Rotterdam"
        elif city.lower() == "nederhorst den berg":
            city = "Nederhorst den Berg"
        elif city.lower() == "huis ter heide":
            city = "Huis ter Heide"
        elif city.lower() == "the hague":
            city = "Den Haag"
        elif city.lower() in ["almere stad", "almere-stad"]:
            city = "Almere"
            
        self._parsed_city = city
        

class HomeResults:
    def __getitem__(self, n: int) -> Home:
        return self.homes[n]
            
    def __repr__(self):
        return str([home for home in self.homes])
    
    def __init__(self, source: str, raw: requests.models.Response):
        self.homes: list[Home] = []
        self._skipped = 0
        self._last_skip_error: Exception | None = None
        if source == "vesteda":
            self.parse_vesteda(raw)
        elif source == "alliantie":
            self.parse_alliantie(raw)
        elif source == "vbt":
            self.parse_vbt(raw)
        elif source == "krk":
            self.parse_krk(raw)
        elif source == "woonmatchwaterland":
            self.parse_woonmatchwaterland(raw)
        elif "woningnet_" in source:
            self.parse_woningnet_dak(raw, source.split("_")[1])
        elif source == "funda":
            self.parse_funda(raw)
        elif source == "rebo":
            self.parse_rebo(raw)
        elif source == "nmg":
            self.parse_nmg(raw)
        elif source == "vbo":
            self.parse_vbo(raw)
        elif source == "atta":
            self.parse_atta(raw)
        elif source == "ooms":
            self.parse_ooms(raw)
        elif source == "woonzeker":
            self.parse_woonzeker(raw)
        elif source == "woonin":
            self.parse_woonin(raw)
        elif source == "woonnet_rijnmond":
            self.parse_woonnet_rijnmond(raw)
        elif source == 'entree':
            self.parse_entree(raw)
        elif "hexia_" in source:
            self.parse_hexia(raw, source.split("_")[1])
        elif source == "123wonen":
            self.parse_123wonen(raw)
        elif source == "roofz":
            self.parse_roofz(raw)
        elif source == "vanderlinden":
            self.parse_vanderlinden(raw)
        elif source == "wooove":
            self.parse_wooove(raw)
        elif source == "ikwilhuren":
            self.parse_ikwilhuren(raw)
        elif source == "maxxhuren":
            self.parse_maxxhuren(raw)
        elif source == "hoekstra":
            self.parse_hoekstra(raw)
        elif source == "easylease":
            self.parse_easylease(raw)
        elif source == "beumer":
            self.parse_beumer(raw)
        elif source == "nederwoon":
            self.parse_nederwoon(raw)
        elif source == "livresidential":
            self.parse_livresidential(raw)
        elif source == "huurportaal":
            self.parse_huurportaal(raw)
        elif source == "grunoverhuur":
            self.parse_grunoverhuur(raw)
        elif source == "yourhouse":
            self.parse_yourhouse(raw)
        elif source == "athome":
            self.parse_athome(raw)
        elif source == "interhouse":
            self.parse_interhouse(raw)
        elif source == "housinganywhere":
            self.parse_housinganywhere(raw)
        elif source == "kamernet":
            self.parse_kamernet(raw)
        elif source == "mfvastgoed":
            self.parse_mfvastgoed(raw)
        elif source == "househunting":
            self.parse_househunting(raw)
        elif source == "woonstadrotterdam":
            self.parse_woonstadrotterdam(raw)
        elif source == "hefwonen":
            self.parse_hefwonen(raw)
        else:
            raise ValueError(f"Unknown source: {source}")

        # Every listing failed: the response format probably changed, so surface it
        if self._skipped and not self.homes:
            raise ValueError(
                f"No {source} listings parsed, {self._skipped} malformed listing(s) skipped. Last error: {repr(self._last_skip_error)}"
            )

    @contextmanager
    def _skip_bad_listing(self, agency: str):
        """Wrap one listing's parsing so a malformed listing is skipped instead of failing the whole scrape."""
        try:
            yield
        except Exception as e:
            self._skipped += 1
            self._last_skip_error = e
            logging.warning(f"Skipping malformed {agency} listing: {repr(e)}")

    def parse_hexia(self, r: requests.models.Response, corp: str):
        payload = json.loads(r.content)
        # hexia.io API returns "data"; older portal-hosted feeds (woninghuren) return "result"
        results = payload["data"] if "data" in payload else payload["result"]

        for res in results:
            with self._skip_bad_listing(f"hexia_{corp}"):
                # Filter out non-rentable properties
                if not res['rentBuy'] == 'Huur':
                    continue
                # Filter out parking spaces and storage ("voorVoertuig")
                dwelling_type = res.get("dwellingType")
                if isinstance(dwelling_type, dict) and dwelling_type.get("categorie") not in (None, "woning"):
                    continue
                # Filter out listings that don't have all info
                if (
                    "city" not in res
                    or not res["city"]
                    or "name" not in res["city"]
                    or "street" not in res
                    or "houseNumber" not in res
                    or "netRent" not in res 
                    or "urlKey" not in res
                ):
                    continue
            
                home = Home(agency=f"hexia_{corp}")
                home.city = res['city']['name']

                # If there is an addition to the housenumber defined, format with that instead
                if "houseNumberAddition" in res and res['houseNumberAddition']:
                    home.address = f"{res['street']} {res['houseNumber']} {res['houseNumberAddition']}"
                elif "street" in res and "houseNumber" in res:
                    home.address = f"{res['street']} {res['houseNumber']}"

                # Price is sometimes whole euros, sometimes not. But is always in period instead of comma
                # Use default python float to int rounding method
                home.price = int(float(res['netRent']))

                # Hexia returns sqm as "areaDwelling" on some listings. Many listings omit it.
                sqm = res.get("areaDwelling")
                if sqm is not None:
                    try:
                        sqm_i = int(float(sqm))
                        if 0 < sqm_i < 2000:
                            home.sqm = sqm_i
                    except (TypeError, ValueError):
                        pass

                # Since the customers of this platform can have different subdomains, paths etc..
                # We have to map the corporation to a full path where the listing is accessible
                map = {
                    'antares': 'https://wonen.thuisbijantares.nl/aanbod/nu-te-huur/te-huur/details/',
                    'dewoningzoeker': 'https://www.dewoningzoeker.nl/aanbod/te-huur/details/',
                    'frieslandhuurt': 'https://www.frieslandhuurt.nl/nu-te-huur/woningen/details/',
                    'hollandrijnland': 'https://www.hureninhollandrijnland.nl/aanbod/nu-te-huur/huurwoningen/details/',
                    'hwwonen': 'https://www.thuisbijhwwonen.nl/aanbod/nu-te-huur/huurwoningen/details/',
                    'klikvoorwonen': 'https://www.klikvoorwonen.nl/aanbod/nu-te-huur/huurwoningen/details/',
                    'mercatus-aanbod': 'https://woningaanbod.mercatus.nl/aanbod/te-huur/details/',
                    'mosaic-plaza': 'https://plaza.newnewnew.space/aanbod/huurwoningen/details/',
                    'noordveluwe': 'https://www.hurennoordveluwe.nl/aanbod/nu-te-huur/huurwoningen/details/',
                    'oostwestwonen': 'https://woningzoeken.oostwestwonen.nl/aanbod/nu-te-huur/huurwoningen/details/',
                    'studentenenschede': 'https://www.roomspot.nl/aanbod/te-huur/details/',
                    'svnk': 'https://www.svnk.nl/aanbod/nu-te-huur/huurwoningen/details/',
                    'thuisindeachterhoek': 'https://www.thuisindeachterhoek.nl/aanbod/te-huur/details/',
                    'thuisinlimburg': 'https://www.thuisinlimburg.nl/aanbod/nu-te-huur/huurwoningen/details/',
                    'thuiskompas': 'https://www.thuiskompas.nl/aanbod/nu-te-huur/te-huur/details/',
                    'thuispoort': 'https://www.thuispoort.nl/aanbod/te-huur/details/',
                    'thuispoortstudenten': 'https://www.thuispoortstudentenwoningen.nl/aanbod/details/',
                    'woninghuren': 'https://www.woninghuren.nl/aanbod/te-huur/details/',
                    'woninginzicht': 'https://www.woninginzicht.nl/aanbod/te-huur/details/',
                    'wooniezie': 'https://www.wooniezie.nl/aanbod/nu-te-huur/te-huur/details/',
                    'woonkeusstedendriehoek': 'https://www.woonkeus-stedendriehoek.nl/aanbod/nu-te-huur/huurwoningen/details/',
                    'woonnethaaglanden': 'https://www.woonnet-haaglanden.nl/aanbod/nu-te-huur/te-huur/details/',
                    'woontij': 'https://www.wonenindekop.nl/aanbod/nu-te-huur/huurwoningen/details/',
                    'zuidwestwonen': 'https://www.zuidwestwonen.nl/aanbod/nu-te-huur/huurwoningen/details/'
                }
                home.url = f"{map[corp]}{res['urlKey']}"

                self.homes.append(home)

    def parse_woonnet_rijnmond(self, r: requests.models.Response):
        results = json.loads(r.content)["data"]["housingPublications"]["nodes"]["edges"]
        for res in results:
            with self._skip_bad_listing("woonnet_rijnmond"):
                home = Home(agency="woonnet_rijnmond")
                home.address = res["node"]["unit"]["location"]["addressLine1"]
                home.city = res["node"]["unit"]["location"]["addressLine2"]
                home.url = f"https://www.woonnetrijnmond.nl/nl-NL/aanbod/advertentie/{res['node']['unit']['slug']['value']}"
                home.price = int(res["node"]["unit"]["basicRent"]["exact"])
                self.homes.append(home)
        
    def parse_woonin(self, r: requests.models.Response):
        results = json.loads(r.content)['objects']
        for res in results:
            if res.get("type") != "huur":
                continue

            # Exclude unavailable/rented listings.
            unavailable_tokens = ("verhuurd", "onder optie", "withdrawn", "rentedwithreservation", "unavailable")
            status_fields = " ".join(
                str(res.get(field, "")).lower()
                for field in ("className", "status", "statusLabel", "verhuurStatus")
            )
            if res.get("verhuurd", False) or any(token in status_fields for token in unavailable_tokens):
                continue

            street = str(res.get("straat", "")).strip()
            house_number = str(res.get("huisnummer", "")).strip()
            if not street:
                continue

            # Woonin now returns house number in a separate field for many listings.
            if house_number and not re.search(r"\d", street):
                address = f"{street} {house_number}".strip()
            else:
                address = street

            # Project listings do not have a house number and should be skipped.
            if not re.search(r"\d", address):
                continue

            price_raw = str(res.get("vraagPrijs", ""))
            digits = re.sub(r"[^\d]", "", price_raw)
            if not digits:
                continue

            home = Home(agency="woonin")
            home.address = address
            home.city = str(res.get("plaats", "")).strip()
            home.url = f"https://ik-zoek.woonin.nl{res['url']}"  # Given URL links directly to listing
            home.price = int(digits)
            self.homes.append(home)
    
    def parse_vesteda(self, r: requests.models.Response):
        results = json.loads(r.content)["results"]["objects"]
            
        for res in results:
            with self._skip_bad_listing("vesteda"):
                # Filter non-available properties
                # Status 0 seems to be that the property is a project
                # Status > 1 seems to be unavailable
                if res["status"] != 1:
                    continue
            
                # I don't think seniors are really into Telegram
                if res["onlySixtyFivePlus"]:
                    continue
            
                home = Home(agency="vesteda")
                home.address = f"{res['street']} {res['houseNumber']}"
                if res["houseNumberAddition"] is not None:
                    home.address += f"{res['houseNumberAddition']}"
                home.city = res["city"]
                home.url = "https://vesteda.com" + res["url"]
                home.price = int(res["priceUnformatted"])
                try:
                    sqm = res.get("size")
                    if sqm not in (None, "", 0, "0"):
                        sqm_i = int(float(sqm))
                        if 0 < sqm_i < 2000:
                            home.sqm = sqm_i
                except (TypeError, ValueError):
                    pass
                self.homes.append(home)
        
    def parse_vbt(self, r: requests.models.Response):
        results = json.loads(r.content)["houses"]
        
        for res in results:
            with self._skip_bad_listing("vbt"):
                # Filter Bouwinvest results to not have double results
                if res["isBouwinvest"]:
                    continue
            
                home = Home(agency="vbt")
                home.address = res["address"]["house"]
                home.city = res["address"]["city"]
                home.url = res["source"]["externalLink"]
                home.price = int(res["prices"]["rental"]["price"])
                self.homes.append(home)
            
    def parse_alliantie(self, r: requests.models.Response):
        results = json.loads(r.content)["data"]
        
        for res in results:
            with self._skip_bad_listing("alliantie"):
                # Filter results not in selection because why the FUCK would you include
                # parameters and then not actually use them in your FUCKING API
                if not res["isInSelection"]:
                    continue
                
                home = Home(agency="alliantie")
                home.address = res["address"]
                # this is a dirty hack because what website with rental homes does not
                # include the city AT ALL in their FUCKING API RESPONSES
                city_start = res["url"].index('/') + 1
                city_end = res["url"][city_start:].index('/') + city_start
                home.city = res["url"][city_start:city_end].capitalize()
                home.url = "https://ik-zoek.de-alliantie.nl/" + res["url"].replace(" ", "%20")
                home.price = int(res["price"][2:].replace('.', ''))
                try:
                    sqm = res.get("size")
                    if sqm not in (None, "", 0, "0"):
                        sqm_i = int(float(sqm))
                        if 0 < sqm_i < 2000:
                            home.sqm = sqm_i
                except (TypeError, ValueError):
                    pass
                self.homes.append(home)
            
    def parse_woningnet_dak(self, r: requests.models.Response, regio: str):
        results = json.loads(r.content)["data"]["PublicatieLijst"]["List"]
        
        for res in results:
            with self._skip_bad_listing(f"woningnet_{regio}"):
                # Filter seniorenwoningen and items without prices
                if "Seniorenwoning" in res["PublicatieLabel"] or res["Eenheid"]["Brutohuur"] == "0.0":
                    continue
            
                home = Home(agency=f"woningnet_{regio}")
                home.address = f"{res['Adres']['Straatnaam']} {res['Adres']['Huisnummer']}"
                if res["Adres"]["HuisnummerToevoeging"]:
                    home.address = f"{home.address} {res['Adres']['HuisnummerToevoeging']}"
                home.city = res["Adres"]["Woonplaats"]
                home.url = f"https://{regio}.mijndak.nl/HuisDetails?PublicatieId={res['Id']}"
                home.price = int(float(res["Eenheid"]["Brutohuur"]))
                sqm = -1
                try:
                    # Seen in live responses as strings like "51.00".
                    raw = res.get("Eenheid", {}).get("WoonVertrekkenTotOpp")
                    if raw in (None, "", "0", "0.0", "0.00", 0):
                        raw = res.get("Eenheid", {}).get("TotaleOppervlakte")
                    if raw not in (None, "", "0", "0.0", "0.00", 0):
                        sqm = int(float(raw))
                        if sqm <= 0:
                            sqm = -1
                except Exception:
                    sqm = -1
                home.sqm = sqm
                self.homes.append(home)
            
    def parse_krk(self, r: requests.models.Response):
        results = json.loads(r.content)["objects"]
    
        for res in results:
            with self._skip_bad_listing("krk"):
                # Filter non-rental and unavailable properties
                if res["buy_or_rent"] != "rent" or res["availability_status"].lower() != "beschikbaar":
                    continue
    
                home = Home(agency="krk")
                home.address = res["short_title"]
                home.city = res["place"]
                home.url = res["url"]
                home.price = int(res["rent_price"])
                self.homes.append(home)
            
    def parse_funda(self, r: requests.models.Response):
        response = json.loads(r.content)["responses"][0]
        # Funda's Elasticsearch _msearch endpoint returns HTTP 200 even when the
        # individual query fails: the failing sub-response carries an `error`
        # object and a non-200 `status` instead of `hits`. Surface that instead
        # of a bare KeyError: 'hits' so the real cause is visible in the alert.
        if "hits" not in response:
            status = response.get("status")
            error = response.get("error", response)
            raise ValueError(f"Funda returned no hits (status={status}): {json.dumps(error)[:1000]}")
        results = response["hits"]["hits"]

        for res in results:
            with self._skip_bad_listing("funda"):
                # Some listings don't have house numbers, so skip
                if "house_number" not in res["_source"]["address"].keys():
                    continue
                # Some listings don't have a rent_price, skip as well
                if "rent_price" not in res["_source"]["price"].keys():
                    continue
        
                home = Home(agency="funda")

                home.address = f"{res['_source']['address']['street_name']} {res['_source']['address']['house_number']}"
                if "house_number_suffix" in res["_source"]["address"].keys():
                    suffix = res["_source"]["address"]["house_number_suffix"]
                    if '-' not in suffix and '+' not in suffix:
                        suffix = f" {suffix}"
                    home.address += f"{suffix}"
            
                home.city = res["_source"]["address"]["city"]
                home.url = "https://funda.nl" + res["_source"]["object_detail_page_relative_url"]
                home.price = res["_source"]["price"]["rent_price"][0]

                # Funda search results may include a usable sqm in `_source.floor_area`.
                # Keep parsing defensive: treat unknown/ambiguous values as "unknown" (-1).
                sqm = -1
                try:
                    floor_area = res["_source"].get("floor_area")
                    if isinstance(floor_area, list) and floor_area:
                        if isinstance(floor_area[0], (int, float)) and floor_area[0] > 0:
                            sqm = int(floor_area[0])
                    if sqm == -1:
                        far = res["_source"].get("floor_area_range")
                        if isinstance(far, dict):
                            gte = far.get("gte")
                            lte = far.get("lte")
                            if isinstance(gte, (int, float)) and isinstance(lte, (int, float)) and gte == lte and gte > 0:
                                sqm = int(gte)
                except Exception:
                    sqm = -1
                home.sqm = sqm
            
                self.homes.append(home)
            
    def parse_rebo(self, r: requests.models.Response):
        results = json.loads(r.content)["data"]
        for res in results:
            # Skip a malformed listing instead of failing the whole scrape
            try:
                if (res.get("status_mapped") or {}).get("key") != "for_rent":
                    continue
                if (res.get("type") or {}).get("key") != "rent" or res.get("private"):
                    continue
                street = str(res["street"]).strip()
                number = str(res["house_number"] or "").strip()
                addon = str(res.get("house_number_addon") or "").strip()
                city = str(res["city"]).strip()
                url = str(res["url"] or "").strip()
                price = int(float(res["rental_price"]))
            except (KeyError, TypeError, ValueError, AttributeError) as e:
                logging.warning(f"Skipping REBO listing {res.get('slug')!r}: {repr(e)}")
                continue
            if not (street and number and city and url) or price <= 0:
                continue
            if addon:
                number += addon if addon[0].isalpha() else f"-{addon}"
            home = Home(agency="rebo")
            home.address = f"{street} {number}"
            home.city = city
            home.url = "https://www.rebogroep.nl" + url if url.startswith("/") else url
            home.price = price
            try:
                sqm = res.get("surface_living")
                if sqm not in (None, "", 0, "0"):
                    sqm_i = int(float(sqm))
                    if 0 < sqm_i < 2000:
                        home.sqm = sqm_i
            except (TypeError, ValueError):
                pass
            self.homes.append(home)

    def parse_nmg(self, r: requests.models.Response):
        results = BeautifulSoup(r.content, "html.parser").find_all("article", class_="house huur")
        for res in results:
            with self._skip_bad_listing("nmg"):
                home = Home(agency="nmg")
                content = res.find_all("div", class_="house__content")[0]
                if address_tag := content.select_one('.house__heading h2'):
                    home.address = address_tag.text.strip().split('\t\t\t\t')[0]
                if city_tag := content.select_one('.house__heading h2 span'):
                    home.city = city_tag.text.strip()
                if url_tag := res.select_one('.house__overlay'):
                    home.url = str(url_tag["href"])
                # Remove all non-numeric characters from the price
                if price_tag := res.select_one('.house__list-item .house__icon--value + span'):
                    rawprice = price_tag.text.strip()
                    home.price = int(re.sub(r'\D', '', rawprice))
                if (home.address and home.city and home.url and home.price):
                    self.homes.append(home)

    def parse_vbo(self, r: requests.models.Response):
        results = BeautifulSoup(r.content, "html.parser").find_all("a", class_="propertyLink")
        for res in results:
            with self._skip_bad_listing("vbo"):
                home = Home(agency="vbo")
                home.url = str(res["href"])
                if address_tag := res.select_one(".street"):
                    home.address = address_tag.text.strip()
                if city_tag := res.select_one(".city"):
                    home.city = city_tag.text.strip()
                if price_tag := res.select_one(".price"):
                    rawprice = price_tag.text
                    end = rawprice.index(",") # Every price is terminated with a trailing ,
                    home.price = int(rawprice[2:end].replace(".", ""))
                # Seen on aanbod.vastgoednederland.nl as: <span class="icon icon-meter"></span> 115 m²
                try:
                    sqm = None
                    if meter_tag := res.select_one(".icon-meter"):
                        li = meter_tag.find_parent("li")
                        if li:
                            m = re.search(r"(\d{1,4})\s*(?:m2|m²)", li.get_text(" ", strip=True), re.IGNORECASE)
                            if m:
                                sqm = int(m.group(1))
                    if sqm is None:
                        m = re.search(r"(\d{1,4})\s*(?:m2|m²)", res.get_text(" ", strip=True), re.IGNORECASE)
                        if m:
                            sqm = int(m.group(1))
                    if sqm is not None and 0 < sqm < 2000:
                        home.sqm = sqm
                except Exception:
                    pass
                if (home.address and home.city and home.url and home.price):
                    self.homes.append(home)

    def parse_atta(self, r: requests.models.Response):
        results = BeautifulSoup(r.content, "html.parser").find_all("div", class_="list__object")
        for res in results:
            with self._skip_bad_listing("atta"):
                home = Home(agency="atta")
                if url_tag := res.select_one("a"):
                    home.url = str(url_tag["href"])
                if address_tag := res.select_one(".object-list__address"):
                    home.address = address_tag.text
                if city_tag := res.select_one(".object-list__city"):
                    home.city = city_tag.text.strip()
                if price_tag := res.select_one(".object-list__price"):
                    home.price = int(price_tag.text[2:].replace(".", ""))
                if (home.address and home.city and home.url and home.price):
                    self.homes.append(home)

    def parse_ooms(self, r: requests.models.Response):
        results = json.loads(r.content)["objects"]
        for res in results:
            with self._skip_bad_listing("ooms"):
                if res["filters"]["buy_rent"] != "rent":
                    continue
                home = Home(agency="ooms")
                home.url = f"https://ooms.com/wonen/aanbod/{res['slug']}"

                addition = res.get("house_number_addition")
                # Explicitly check for None because it can be {"house_number_addition": None}
                # in which case using a default value in `get` would not work
                if addition == None:
                    addition = ""

                home.address = f"{res['street_name']} {res['house_number']} {addition}"
                home.city = res["place"]
                home.price = res["rent_price"]
                self.homes.append(home)

    def parse_woonmatchwaterland(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")
        script = soup.find("script", id="__NEXT_DATA__", type="application/json")
        if script is not None and script.string:
            # Convert the JSON text to a Python object
            results = json.loads(script.string)["props"]["pageProps"]["houses"]
            if results:
                for res in results:
                    with self._skip_bad_listing("woonmatchwaterland"):
                        home = Home(agency="woonmatchwaterland")
                        home.address = res["address"]["street"] + " " + str(res["address"]["number"])
                        home.city = res["address"]["city"]
                        home.url = "https://woonmatchwaterland.nl/houses/" + res["advert"]
                        home.price = int(float(res["details"]["grossrent"]))
                        self.homes.append(home)

    def parse_entree(self, r: requests.models.Response):
        results = json.loads(r.content)["data"]["housingPublications"]["nodes"]["edges"]
        for res in results:
            with self._skip_bad_listing("entree"):
                unit = res["node"]["unit"]
                # Complexes and clusters are projects, not single homes
                if unit["unitUsageType"] != "STANDARD":
                    continue
                types = [t["node"]["name"] for t in unit["types"]["edges"]]
                if "Garage" in types or "Parkeerplaats" in types:
                    continue

                home = Home(agency="entree")
                # Some additions come with a stray space, like "Straat 103 -1"
                address = " ".join(unit["location"]["addressLine1"].split())
                home.address = re.sub(r"(\d) -(\w)", r"\1-\2", address)
                if not re.search(r"\d", home.address):
                    continue
                home.city = unit["location"]["addressLine2"]
                home.price = int(unit["basicRent"]["exact"])
                home.url = f"https://www.entree.nu/nl-NL/aanbod/advertentie/{unit['slug']['value']}"

                # Surfaces are in mm2, and 0 when unknown
                for dimension in (unit.get("dimensions") or {}).get("edges") or []:
                    if dimension["node"]["area"] == "TOTAL":
                        sqm = round((dimension["node"]["surfaceArea"] or 0) / 1_000_000)
                        if 0 < sqm < 2000:
                            home.sqm = sqm
                self.homes.append(home)

    """
    Woonzeker Rentals has a really weird structure. They load all the data
    in a JSON object on page load and then afterwards fill in the rest of the HTML
    with that data.
    """
    def parse_woonzeker(self, r: requests.models.Response):
        # As of 2026-02, Woonzeker exposes a JSON endpoint:
        #   /api/ms/listing/properties?...&filter[import_type]=RentResident
        # Prefer this when the response is JSON.
        ct = (r.headers.get("content-type") or "").lower()
        if "application/json" in ct:
            try:
                payload = json.loads(r.content)
            except (TypeError, ValueError):
                return

            results = payload.get("data", [])
            if not isinstance(results, list):
                return

            for res in results:
                try:
                    status = res.get("status")
                    if isinstance(status, dict):
                        status_code = str(status.get("code") or status.get("label") or "")
                    else:
                        status_code = str(status or "")
                    status_l = status_code.lower()
                    if any(x in status_l for x in [
                        "verhuurd",
                        "onder optie",
                        "withdrawn",
                        "rentedwithreservation",
                        "rented_out",
                        "unavailable",
                        "pending_offer",
                        "occupied",
                        "sold",
                        "with_contingencies",
                    ]):
                        continue

                    address = res.get("address") or {}
                    street = str(address.get("street") or "").strip()
                    city = str(address.get("location") or "").strip()
                    house_number = str(address.get("house_number") or "").strip()
                    ext = str(address.get("house_number_extension") or "").strip()

                    # Filter out project/complex listings without a house number.
                    if not street or not city or not house_number or not re.search(r"\d", house_number):
                        continue

                    # Avoid double-appending extensions (often already included in house_number).
                    hn = house_number
                    if ext and not hn.lower().endswith(ext.lower()):
                        if hn.endswith(("-", " ")):
                            hn = (hn + ext).strip()
                        else:
                            hn = hn + ext

                    slug = str(res.get("slug") or "").strip()
                    if not slug:
                        continue

                    home = Home(agency="woonzeker")
                    home.address = f"{street} {hn}".strip()
                    home.city = city

                    import_type = str(res.get("import_type") or "").lower()
                    if "rent" in import_type:
                        home.url = f"https://woonzeker.com/huur/woningen/{slug}"
                    elif "buy" in import_type:
                        home.url = f"https://woonzeker.com/koop/woningen/{slug}"
                    else:
                        # Default to rentals; the target row currently filters to RentResident.
                        home.url = f"https://woonzeker.com/huur/woningen/{slug}"

                    handover = res.get("handover") or {}
                    price = handover.get("price", None)
                    if price is None:
                        price = res.get("price", None)
                    if price is None:
                        continue
                    if isinstance(price, (int, float)):
                        home.price = int(price)
                    else:
                        digits = re.sub(r"[^0-9]", "", str(price))
                        if not digits:
                            continue
                        home.price = int(digits)

                    # Optional sqm
                    characteristic = res.get("characteristic") or {}
                    sqm = characteristic.get("living_area") or characteristic.get("total_area") or characteristic.get("total_available_area")
                    if sqm not in (None, "", 0, "0"):
                        try:
                            sqm_i = int(float(str(sqm).replace(",", ".")))
                            if 0 < sqm_i < 2000:
                                home.sqm = sqm_i
                        except (TypeError, ValueError):
                            pass

                    if (home.address and home.city and home.url and home.price):
                        self.homes.append(home)
                except Exception:
                    continue

            return

        # Fallback: legacy Nuxt 2-ish HTML parsing (kept for backward compatibility).
        try:
            soup = BeautifulSoup(r.content, "html.parser")
            script_text = ""
            for s in soup.find_all("script"):
                if s.string and "rent:[" in s.string:
                    script_text = s.string
                    break
            if not script_text:
                return

            needle = "rent:["  # We care about the value of the 'rent' attribute
            start = script_text.find(needle) + len(needle) - 1
            end = script_text.find(",configuration")  # configuration is the next attribute
            if start <= 0 or end <= start:
                return
            results = chompjs.parse_js_object(script_text[start:end])

            # Now, we need to get all the possible variables
            func_needle = "window.__NUXT__=(function("
            func_start = script_text.find(func_needle)
            func_end = script_text.find(")", func_start)
            func_args = script_text[func_start + len(func_needle):func_end].split(",")
            param_needle = "}("
            param_start = script_text.find(param_needle)
            param_end = script_text.find("));", param_start)
            params = next(csv.reader([script_text[param_start + len(param_needle):param_end]], skipinitialspace=True))

            mapping = {}
            for i in range(0, min(len(func_args), len(params))):
                mapping[func_args[i]] = params[i]

            def mapping_or_raw(s: str):
                return mapping.get(s, s)

            for res in results:
                with self._skip_bad_listing("woonzeker"):
                    home = Home(agency="woonzeker")

                    if mapping_or_raw(res.get("mappedStatus", "")).lower() == "onder optie":
                        continue  # This house is already gone

                    address = res.get("address", {})
                    slug = res.get("slug", "")
                    extract_regex = re.compile(r"(.*)-([0-9]+)(-([a-zA-Z0-9]+))?")
                    matches = extract_regex.match(slug)
                    if not matches:
                        logging.warning(f"Unable to pattern match woonzeker slug: {slug}")
                        continue

                    ext = matches.group(4)
                    if ext:
                        hn_ext = address.get("houseNumberExtension", "")
                        if hn_ext and (hn_ext not in mapping or ext.lower() == str(hn_ext).lower()):
                            ext = hn_ext
                        elif hn_ext in mapping:
                            ext = mapping[hn_ext]
                        home.address = f"{mapping_or_raw(address.get('street', ''))} {mapping_or_raw(address.get('houseNumber', ''))} {ext}".strip()
                    else:
                        home.address = f"{mapping_or_raw(address.get('street', ''))} {mapping_or_raw(address.get('houseNumber', ''))}".strip()

                    home.city = mapping_or_raw(address.get("location", ""))
                    home.url = "https://woonzeker.com/aanbod/" + parse.quote(home.city + "/" + slug)
                    home.price = int(mapping_or_raw(res.get("handover", {}).get("price", -1)))

                    if (home.address and home.city and home.url and home.price and home.price > 0):
                        self.homes.append(home)
        except Exception:
            return


    def parse_123wonen(self, r: requests.models.Response):
        results = json.loads(r.content)['pointers']
        for res in results:
            with self._skip_bad_listing("123wonen"):
                if res['transaction'] == 'Verhuur':
                    home = Home(agency="123wonen")
                    home.url = f"https://www.123wonen.nl/{res['detailurl']}"
                    if res['address_num_extra']:
                        home.address = f"{res['address']} {res['address_num']}{res['address_num_extra']}"
                    else:
                        home.address = f"{res['address']} {res['address_num']}"
                    home.city = res['city']
                    home.price = int(res['price'])
                    self.homes.append(home)

    def parse_roofz(self, r: requests.models.Response):
        data = r.json()
        results = data.get("data", [])

        # Fetch remaining pages
        meta = data.get("meta", {})
        last_page = meta.get("last_page", 1)
        if last_page > 1:
            for page in range(2, last_page + 1):
                url = r.url.split("?")[0] + f"?page={page}"
                page_r = requests.get(url, headers=dict(r.request.headers))
                if page_r.status_code == 200:
                    results.extend(page_r.json().get("data", []))

        for res in results:
            with self._skip_bad_listing("roofz"):
                addr = res.get("address", {})
                ho = res.get("handover", {})
                status = res.get("status", {})
                status_code = status.get("code", "") if isinstance(status, dict) else str(status)
                stage = str(res.get("stage", ""))

                # Filter already-rented, under-option and occupied listings
                if status_code in ("occupied", "unavailable"):
                    continue
                if stage in ("occupied", "option"):
                    continue

                street = addr.get("street", "")
                house_num = str(addr.get("house_number", ""))
                ext = addr.get("house_number_addition", "")
                city = addr.get("location", "")
                price = ho.get("price", 0)
                slug = res.get("slug", "")

                if not street or not house_num or not city or not price:
                    continue

                home = Home(agency="roofz")
                home.address = f"{street} {house_num}"
                if ext:
                    home.address += f" {ext}"
                home.city = city
                home.url = f"https://roofz.eu/huur/woningen/{slug}"
                home.price = int(float(price))
                living_area = res.get("characteristic", {}).get("living_area")
                if living_area:
                    home.sqm = int(living_area)
                self.homes.append(home)

    def parse_vanderlinden(self, r: requests.models.Response):
        results = BeautifulSoup(r.content, "html.parser").find_all("div", class_="woninginfo")
        for res in results:
            # Filter "Onder optie" listings (already taken)
            label = res.find("div", class_="fotolabel")
            if label and "onder optie" in label.text.lower():
                continue

            address_tag = res.select_one("strong")
            city_tag = res.select_one("div.text-80.mb-0")
            price_tag = res.select_one("div.mt-2")
            url_tag = res.select_one("a.blocklink")
            if not address_tag or not city_tag or not price_tag or not url_tag:
                continue

            address = address_tag.text.strip()
            # Skip project/complex listings without a house number
            if not any(c.isdigit() for c in address):
                continue

            home = Home(agency="vanderlinden")
            home.address = address
            # City is a direct text node in the div; ignore text from child elements
            # (e.g. <span>Studentenwoning</span>, <span>Beschikbaar /</span>)
            city_text = ''.join(
                child for child in city_tag.children if isinstance(child, NavigableString)
            ).strip()
            home.city = city_text
            home.url = "https://www.vanderlinden.nl" + str(url_tag["href"])
            # Price format: "€ 1.184 per maand" or "€ 1.090 - 1.160" (range, use lowest)
            # Some listings say "Op aanvraag" (on request), skip those
            raw_price = price_tag.text.strip()
            raw_price = raw_price.split("per")[0].strip()  # Remove "per maand"
            raw_price = raw_price.replace("€", "").strip()
            raw_price = raw_price.split("-")[0].strip()  # Take lowest price in range
            try:
                home.price = int(raw_price.replace(".", ""))
            except ValueError:
                continue
            # Seen as: <span class="kikol kiko-square-footage"></span> 25 m²
            try:
                sqm = None
                if sqm_tag := res.select_one(".kiko-square-footage"):
                    parent = sqm_tag.parent
                    if parent:
                        m = re.search(r"(\d{1,4})\s*(?:m2|m²)", parent.get_text(" ", strip=True), re.IGNORECASE)
                        if m:
                            sqm = int(m.group(1))
                if sqm is not None and 0 < sqm < 2000:
                    home.sqm = sqm
            except Exception:
                pass
            self.homes.append(home)

    def parse_wooove(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")
        results = soup.select(".woningList > a[href]")

        unavailable_keywords = [
            "verhuurd",
            "onder optie",
            "onder voorbehoud",
            "withdrawn",
            "rentedwithreservation",
            "rented",
            "not available",
        ]

        for res in results:
            status_text = " ".join(
                node.get_text(" ", strip=True).lower()
                for node in res.select(".statusbutton")
            )
            if any(keyword in status_text for keyword in unavailable_keywords):
                continue

            address_tag = res.select_one(".adresregel .straat")
            city_tag = res.select_one(".adresregel .plaats")
            price_tag = res.select_one(".prijs")
            if not address_tag or not city_tag or not price_tag:
                continue

            address = " ".join(address_tag.get_text(" ", strip=True).split())
            # "0 ong" is a placeholder instead of a real house number and is not trackable.
            if re.search(r"\b0\s*[-]?\s*ong\b", address, flags=re.IGNORECASE):
                continue
            if not re.search(r"\d", address):
                continue

            price_text = price_tag.get_text(" ", strip=True)
            price_digits = ''.join(char for char in price_text if char.isdigit())
            if not price_digits:
                continue

            home = Home(agency="wooove")
            home.address = address
            home.city = city_tag.get_text(" ", strip=True)
            home.url = parse.urljoin("https://hurenbijwooove.nl", str(res["href"]))
            home.price = int(price_digits)
            sqm = re.search(r"Woonoppervlak:\s*(\d+)", res.get_text(" ", strip=True))
            if sqm and 0 < int(sqm.group(1)) < 2000:
                home.sqm = int(sqm.group(1))
            self.homes.append(home)

    def parse_ikwilhuren(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")
        results = soup.select(".card.card-woning")

        unavailable_keywords = [
            "verhuurd",
            "onder optie",
            "onder voorbehoud",
            "withdrawn",
            "rentedwithreservation",
            "rented",
            "not available",
            "niet beschikbaar",
            "gereserveerd",
        ]

        title_prefixes = [
            "Appartement",
            "Eengezinswoning",
            "Maisonnette",
            "Studio",
            "Kamer",
            "Woonhuis",
            "Penthouse",
        ]

        for res in results:
            card_text = res.get_text(" ", strip=True).lower()
            if any(keyword in card_text for keyword in unavailable_keywords):
                continue

            link_tag = res.select_one(".card-title a[href]")
            price_tag = res.select_one(".dotted-spans .fw-bold")
            city_tag = res.select_one(".card-body > span:not(.card-title):not(.small)")
            if not link_tag or not price_tag or not city_tag:
                continue

            address = link_tag.get_text(" ", strip=True)
            for prefix in title_prefixes:
                if address.lower().startswith(prefix.lower() + " "):
                    address = address[len(prefix):].strip()
                    break
            if not re.search(r"\d", address):
                continue

            city_text = city_tag.get_text(" ", strip=True)
            # Format: "1014AG Amsterdam" -> "Amsterdam"
            city = re.sub(r"^\d{4}\s?[A-Za-z]{2}\s+", "", city_text).strip()
            if not city:
                continue

            price_digits = ''.join(ch for ch in price_tag.get_text(" ", strip=True) if ch.isdigit())
            if not price_digits:
                continue

            home = Home(agency="ikwilhuren")
            home.address = address
            home.city = city
            home.url = parse.urljoin("https://ikwilhuren.nu", str(link_tag["href"]))
            home.price = int(price_digits)
            self.homes.append(home)

    def parse_easylease(self, r: requests.models.Response):
        results = json.loads(r.content)
        for res in results["values"]:
            with self._skip_bad_listing("easylease"):
                if res["data"]["label"] == "Nieuw":
                    home = Home(agency="easylease")
                    home.address = res["data"]["locality"]["street"] + " " + res["data"]["locality"]["number"] + res["data"]["locality"]["addition"]
                    home.city = res["data"]["locality"]["city"]
                    home.url = "https://www.easyleasewonen.nl/woning/" + res["page_item_url"]
                    home.price = int(res["data"]["price"])
                    home.sqm = int(res["data"]["surface"])
                    self.homes.append(home)

    def parse_beumer(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")
        results = soup.select("a.card-house")
        for res in results:
            label_tag = res.select_one(".card-house__label")
            if not label_tag or label_tag.get_text(strip=True).lower() != "te huur":
                continue
            address_tag = res.select_one(".card-house__content h3")
            info_tag = res.select_one(".card-house__content > p")
            if not address_tag or not info_tag:
                continue
            address = " ".join(address_tag.get_text(" ", strip=True).split())
            if not re.search(r"\d", address):
                continue
            info_text = info_tag.get_text(" ", strip=True)
            # Format: "Utrecht • € 1.775 ,- p/m"
            parts = info_text.split("•")
            if len(parts) < 2:
                continue
            city = parts[0].strip()
            price_digits = ''.join(ch for ch in parts[1] if ch.isdigit())
            if not city or not price_digits:
                continue
            home = Home(agency="beumer")
            home.address = address
            home.city = city
            home.url = str(res["href"])
            home.price = int(price_digits)
            sqm_tag = res.select_one(".card-house__content__data .icon-house")
            if sqm_tag:
                container = sqm_tag.find_parent("p")
                if container:
                    m = re.search(r"(\d{1,4})\s*m", container.get_text(" ", strip=True))
                    if m:
                        sqm_i = int(m.group(1))
                        if 0 < sqm_i < 2000:
                            home.sqm = sqm_i
            self.homes.append(home)

    def parse_nederwoon(self, r: requests.models.Response):
        results = BeautifulSoup(r.content, "html.parser").select(".location")
        for res in results:
            link_tag = res.select_one("a.see-page-button[href]")
            price_tag = res.select_one(".heading-md.color-primary")
            city_tag = res.select_one(".color-medium.fixed-lh")
            if not link_tag or not price_tag or not city_tag:
                continue

            price_digits = ''.join(ch for ch in price_tag.get_text(" ", strip=True).split(",")[0] if ch.isdigit())
            if not price_digits:
                continue
            home = Home(agency="nederwoon")
            home.price = int(price_digits)

            address = link_tag.get_text(" ", strip=True)
            if not address:
                continue
            # Nederwoon usually has no house number — fall back to price like pararius does.
            if not re.search(r"\d", address):
                address += f" [€{home.price}]"
            home.address = address

            city_text = city_tag.get_text(" ", strip=True)
            home.city = re.sub(r"^\d{4}\s?[A-Za-z]{2}\s+", "", city_text).strip()
            if not home.city:
                continue

            href = str(link_tag["href"])
            home.url = href if href.startswith("http") else "https://www.nederwoon.nl" + href

            for li in res.select("ul li"):
                txt = li.get_text(" ", strip=True)
                if "Woonoppervlakte" in txt or "m²" in txt:
                    m = re.search(r"(\d{1,4})\s*m", txt)
                    if m:
                        sqm_i = int(m.group(1))
                        if 0 < sqm_i < 2000:
                            home.sqm = sqm_i
                    break

            self.homes.append(home)

    def parse_huurportaal(self, r: requests.models.Response):
        # The listing page embeds a schema.org ItemList in a JSON-LD script,
        # which is more stable than the rendered Next.js HTML.
        soup = BeautifulSoup(r.content, "html.parser")

        items = []
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
            except (json.JSONDecodeError, TypeError):
                continue
            main_entity = data.get("mainEntity", {})
            if main_entity.get("@type") == "ItemList":
                items = main_entity.get("itemListElement", [])
                break

        seen: set[tuple[str, str]] = set()
        for element in items:
            item = element.get("item", {})
            offer = item.get("offers", {})

            # Only currently available listings
            if not str(offer.get("availability", "")).endswith("InStock"):
                continue

            offered = offer.get("itemOffered", {})
            address_info = offered.get("address", {})
            street_address = address_info.get("streetAddress", "")
            city = address_info.get("addressLocality", "")
            url = item.get("url") or offer.get("url")
            if not street_address or not city or not url:
                continue

            # streetAddress is "<street> <number>, <postcode> <city>, Netherlands";
            # the first segment is the street and house number.
            address = street_address.split(",")[0].strip()
            if not re.search(r"\d", address):
                continue

            price = offer.get("price")
            try:
                price = int(float(price))
            except (TypeError, ValueError):
                continue

            home = Home(agency="huurportaal")
            home.address = address
            home.city = city
            home.url = url
            home.price = price

            floor_size = offered.get("floorSize", {})
            try:
                sqm = int(float(floor_size.get("value")))
                if 0 < sqm < 2000:
                    home.sqm = sqm
            except (TypeError, ValueError):
                pass

            key = (home.address.lower(), home.city.lower())
            if key in seen:
                continue
            seen.add(key)
            self.homes.append(home)

    def parse_grunoverhuur(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")
        base_url = "https://www.grunoverhuur.nl"

        unavailable_keywords = [
            "verhuurd",
            "onder optie",
            "onder voorbehoud",
            "verkocht",
            "rented",
            "withdrawn",
            "niet beschikbaar",
            "gereserveerd",
        ]

        for card in soup.select("article.objectcontainer"):
            obj = card.select_one("div.object")
            obj_classes = " ".join(obj.get("class", [])).lower() if obj else ""

            status_tag = card.select_one(".object_status")
            status_text = status_tag.get_text(" ", strip=True).lower() if status_tag else ""
            if any(kw in status_text for kw in unavailable_keywords) or "rented" in obj_classes:
                continue

            link = card.select_one("a.sys-property-link[href]") or card.select_one(".datacontainer a[href]")
            if not link:
                continue
            url = parse.urljoin(base_url, str(link["href"]).split("?")[0])

            # The address sits in ".obj_sub_address" ("<street> <nr>, <postcode> <city>");
            # some cards omit it and carry the same string in the title behind a "Te huur:" prefix.
            addr_tag = card.select_one(".obj_sub_address")
            if addr_tag:
                full_address = addr_tag.get_text(" ", strip=True)
            else:
                title_tag = card.select_one(".obj_address")
                full_address = title_tag.get_text(" ", strip=True) if title_tag else ""
                full_address = re.sub(r"(?i)^te\s+(?:huur|koop)\s*:\s*", "", full_address)

            segments = [seg.strip() for seg in full_address.split(",") if seg.strip()]
            if len(segments) < 2:
                continue
            address = " ".join(segments[0].split())
            if not re.search(r"\d", address):
                continue
            # Strip the leading Dutch postcode (e.g. "9718CA" / "9718 CA") to get the city.
            city = re.sub(r"^\s*\d{4}\s*[A-Za-z]{2}\s*", "", segments[1]).strip()
            if not city:
                continue

            price_tag = card.select_one(".obj_price")
            if not price_tag:
                continue
            amount_match = re.search(r"(\d[\d\.,]*)", price_tag.get_text(" ", strip=True))
            if not amount_match:
                continue
            euros = amount_match.group(1).split(",")[0].replace(".", "")
            if not euros.isdigit():
                continue

            home = Home(agency="grunoverhuur")
            home.address = address
            home.city = city
            home.url = url
            home.price = int(euros)

            sqm_tag = card.select_one('.object_sqfeet span[title="Woonoppervlakte"]')
            if sqm_tag:
                sqm_match = re.search(r"(\d{1,4})", sqm_tag.get_text(" ", strip=True))
                if sqm_match:
                    sqm = int(sqm_match.group(1))
                    if 0 < sqm < 2000:
                        home.sqm = sqm

            self.homes.append(home)

    def parse_athome(self, r: requests.models.Response):
        base_url = "https://www.athomevastgoed.nl"

        # Listings are server-rendered into a Vuex store commit as a Laravel
        # paginator object: store.commit('SET_PROPERTIES_COLLECTION', {...}).
        html = r.content.decode("utf-8", "replace")
        marker = "SET_PROPERTIES_COLLECTION',"
        idx = html.find(marker)
        if idx == -1:
            return
        brace = html.find("{", idx + len(marker))
        if brace == -1:
            return
        data = chompjs.parse_js_object(html[brace:])

        unavailable_keywords = [
            "verhuurd",
            "onder optie",
            "onder voorbehoud",
            "verkocht",
            "rented",
            "withdrawn",
            "niet beschikbaar",
            "gereserveerd",
        ]

        for listing in data.get("data", []):
            status = listing.get("status") or {}
            status_lang = status.get("value_lang") or {}
            status_text = " ".join(
                str(v) for v in [status.get("value"), status_lang.get("en"), status_lang.get("nl")] if v
            ).lower()
            if any(kw in status_text for kw in unavailable_keywords):
                continue

            street = (listing.get("street") or "").strip()
            if not street:
                continue

            location = listing.get("location") or {}
            city = (location.get("name") or "").strip()
            if not city:
                continue

            url = (listing.get("url") or "").strip()
            if not url:
                continue

            # Prices look like "2850,00" (comma decimals, no thousands separator).
            euros = (listing.get("ah_price") or "").split(",")[0].replace(".", "")
            if not euros.isdigit() or int(euros) <= 0:
                continue
            price = int(euros)

            # At Home only lists the street, never a house number. Mirror the
            # Pararius handling and append the price so the address stays a
            # usable unique identifier.
            address = street
            if not re.search(r"\d", address):
                address += f" [€{price}]"

            home = Home(agency="athome")
            home.address = address
            home.city = city
            home.url = parse.urljoin(base_url, url)
            home.price = price

            area = listing.get("area")
            if isinstance(area, int) and 0 < area < 2000:
                home.sqm = area

            self.homes.append(home)

    def parse_interhouse(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")

        unavailable_keywords = [
            "verhuurd",
            "onder optie",
            "onder voorbehoud",
            "verkocht",
            "rented",
            "withdrawn",
            "niet beschikbaar",
            "gereserveerd",
        ]

        for card in soup.select("a.c-result-item"):
            url = card.get("href")
            # The feed mixes in for-sale ("koop") listings with otherwise
            # identical markup, so restrict to rentals by their URL path.
            if not url or "/vastgoed/huur/" not in url:
                continue

            # Rented/under-option listings still show up; their status is only
            # reflected in the availability label inside the card text.
            card_text = card.get_text(" ", strip=True).lower()
            if any(keyword in card_text for keyword in unavailable_keywords):
                continue

            address_tag = card.select_one(".c-result-item__title-address")
            city_tag = card.select_one(".c-result-item__location-label")
            price_tag = card.select_one(".c-result-item__price")
            if not address_tag or not city_tag or not price_tag:
                continue

            # Price reads like "€ 2.750 p/mnd Exclusief voorzieningen"; only the
            # amount before "p/mnd" is the monthly rent.
            price_text = price_tag.get_text(" ", strip=True).split("p/mnd")[0]
            price_digits = re.sub(r"\D", "", price_text)
            if not price_digits:
                continue
            price = int(price_digits)

            # Interhouse only lists the street, never a house number. Mirror the
            # At Home / Pararius handling and append the price so the address
            # stays a usable unique identifier.
            address = " ".join(address_tag.get_text(" ", strip=True).split())
            if not re.search(r"\d", address):
                address += f" [€{price}]"

            home = Home(agency="interhouse")
            home.address = address
            home.city = city_tag.get_text(" ", strip=True)
            home.url = url
            home.price = price

            data_table = card.select_one(".c-result-item__data-table")
            if data_table:
                # The living area shows as "Ca. 115 m²" (the "²" is a <sup>, so
                # the text renders as "115 m 2").
                m = re.search(r"(\d{1,4})\s*m\s*[²2]", data_table.get_text(" ", strip=True))
                if m:
                    sqm = int(m.group(1))
                    if 0 < sqm < 2000:
                        home.sqm = sqm

            self.homes.append(home)

    def parse_maxxhuren(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")
        results = soup.select("a.object[href]")

        unavailable_keywords = [
            "verhuurd",
            "onder optie",
            "onder voorbehoud",
            "withdrawn",
            "rentedwithreservation",
            "rented",
            "not available",
            "niet beschikbaar",
            "gereserveerd",
        ]

        for res in results:
            status_text = " ".join(
                tag.get_text(" ", strip=True).lower()
                for tag in res.select(".object-beschikbaar")
            )
            if any(keyword in status_text for keyword in unavailable_keywords):
                continue

            address_tag = res.select_one(".text-block-34")
            city_tag = res.select_one(".plaatsnaam-object")
            price_tag = res.select_one(".huurprijs-object")
            sqm_tag = res.select_one(".oppervlak-object")
            if not address_tag or not city_tag or not price_tag:
                continue

            address = " ".join(address_tag.get_text(" ", strip=True).split())
            if not re.search(r"\d", address):
                continue

            price_text = price_tag.get_text(" ", strip=True)
            amount_match = re.search(r"(\d[\d\.,]*)", price_text)
            if not amount_match:
                continue
            euros = amount_match.group(1).split(",")[0].replace(".", "")
            if not euros.isdigit():
                continue

            home = Home(agency="maxxhuren")
            home.address = address
            home.city = city_tag.get_text(" ", strip=True)
            home.url = parse.urljoin("https://maxxhuren.nl", str(res["href"]))
            home.price = int(euros)
            try:
                if sqm_tag:
                    sqm_text = sqm_tag.get_text(" ", strip=True)
                    m = re.search(r"(\d{1,4})", sqm_text)
                    if m:
                        sqm = int(m.group(1))
                        if 0 < sqm < 2000:
                            home.sqm = sqm
            except Exception:
                pass
            self.homes.append(home)

    def parse_livresidential(self, r: requests.models.Response):
        # Listings are server-rendered; only available homes appear on the
        # overview page, so there is no rented status to filter out. The page has
        # cards for the first 20 homes only, followed by a plain list of all homes
        # ("Bekijk alle beschikbare woningen"), grouped by city.
        soup = BeautifulSoup(r.content, "html.parser")

        seen: set[tuple[str, str]] = set()
        for card in soup.find_all("a", href=re.compile(r"/huurwoningen/[^/]+/[^/]+/[^/]+$")):
            url = card.get("href")
            address_tag = card.find("h3")
            list_item = card.find_parent("li") if not address_tag else None
            if not url or not (address_tag or list_item):
                continue

            # The address reads "<street> <number> <postcode> <city>"; drop the
            # postcode and everything after it to keep just street + number.
            full_address = " ".join((address_tag or card).get_text(" ", strip=True).split())
            address = re.sub(r"\s*\d{4}\s?[A-Z]{2}\b.*$", "", full_address).strip()
            if not address or not re.search(r"\d", address):
                continue

            # The <p> under the address holds "<postcode> <city>".
            city = ""
            for p in card.find_all("p"):
                m = re.match(r"^\d{4}\s?[A-Z]{2}\s+(.+)$", p.get_text(" ", strip=True))
                if m:
                    city = m.group(1).strip()
                    break
            # In the list, the city is the heading above the group.
            if list_item and (heading := card.find_previous("h2")):
                city = heading.get_text(" ", strip=True)

            # Card: "€ 1.358 per maand (excl.)", list: "· 2 kamers · 44 m2 · € 901"
            details = (list_item or card).get_text(" ", strip=True)
            price = None
            m = re.search(r"€\s*(\d[\d.]*)", details)
            if m:
                price = int(m.group(1).replace(".", ""))
            if not city or price is None:
                continue

            home = Home(agency="livresidential")
            home.address = address
            home.city = city
            home.url = parse.urljoin("https://livresidential.nl", str(url))
            home.price = price

            m = re.search(r"(\d{1,4})\s*m2", details)
            if m:
                sqm = int(m.group(1))
                if 0 < sqm < 2000:
                    home.sqm = sqm

            key = (home.address.lower(), home.city.lower())
            if key in seen:
                continue
            seen.add(key)
            self.homes.append(home)

    def parse_hoekstra(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")
        seen: set[tuple[str, str]] = set()

        def normalize_space(text: str) -> str:
            return " ".join(text.split()).strip()

        def parse_price(value):
            if value is None:
                return None
            if isinstance(value, (int, float)):
                return int(float(value))
            price = ''.join(ch for ch in str(value) if ch.isdigit())
            if not price:
                return None
            return int(price)

        def is_unavailable(text: str) -> bool:
            lowered = text.lower()
            blocked = [
                "verhuurd",
                "onder optie",
                "onder voorbehoud",
                "niet beschikbaar",
                "withdrawn",
                "rentedwithreservation",
                "gereserveerd",
                "rented",
                "under option",
                "not available",
            ]
            return any(word in lowered for word in blocked)

        def is_available_status(status_text: str, availability_text: str = "") -> bool:
            status_norm = normalize_space(status_text).lower()
            availability_norm = normalize_space(availability_text).lower()
            combined = f"{status_norm} {availability_norm}".strip()
            if not combined:
                return False
            if is_unavailable(combined):
                return False
            allowed = ["beschikbaar", "available", "immediatelly", "direct beschikbaar"]
            return any(word in combined for word in allowed)

        def add_home(address: str, city: str, url: str, price, status_text: str = ""):
            address = normalize_space(address or "")
            city = normalize_space(city or "")
            url = normalize_space(url or "")
            parsed_price = parse_price(price)
            if not address or not city or not url or not parsed_price:
                return
            # Project/complex listings without a house number are not trackable.
            if not any(c.isdigit() for c in address):
                return
            if is_unavailable(status_text):
                return

            key = (address.lower(), city.lower())
            if key in seen:
                return
            seen.add(key)

            home = Home(agency="hoekstra")
            home.address = address
            home.city = city
            home.url = parse.urljoin("https://verhuur.makelaardijhoekstra.nl/", url)
            home.price = parsed_price
            self.homes.append(home)

        def parse_ld_node(node):
            if not isinstance(node, dict):
                return

            if "itemListElement" in node and isinstance(node["itemListElement"], list):
                for item in node["itemListElement"]:
                    child = item.get("item", item) if isinstance(item, dict) else item
                    parse_ld_node(child)
                return

            address_data = node.get("address", {})
            if isinstance(address_data, list):
                address_data = address_data[0] if address_data else {}
            if not isinstance(address_data, dict):
                address_data = {}

            offers = node.get("offers", {})
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            if not isinstance(offers, dict):
                offers = {}

            street = address_data.get("streetAddress", "")
            city = address_data.get("addressLocality", "") or node.get("addressLocality", "")
            url = node.get("url") or offers.get("url")
            price = (
                offers.get("price")
                or (offers.get("priceSpecification", {}) if isinstance(offers.get("priceSpecification"), dict) else {}).get("price")
                or node.get("price")
            )
            status_text = " ".join(
                [
                    str(node.get("availability", "")),
                    str(offers.get("availability", "")),
                    str(node.get("description", "")),
                    str(node.get("name", "")),
                ]
            )

            if not street and isinstance(node.get("name"), str):
                name = normalize_space(node["name"])
                if "," in name:
                    street, maybe_city = [part.strip() for part in name.split(",", 1)]
                    if not city:
                        city = maybe_city
                else:
                    street = name

            add_home(street, city, url, price, status_text)

        # Primary path: Hoekstra JSON API payload (`/api/pim`, `/api/search`, etc.).
        # The raw HTML page itself does not include listing data server-side.
        try:
            parsed_json = json.loads(r.content)
            if isinstance(parsed_json, dict):
                api_items = parsed_json.get("items")
                if not isinstance(api_items, list):
                    api_items = parsed_json.get("data")
                if not isinstance(api_items, list):
                    api_items = []
            elif isinstance(parsed_json, list):
                api_items = parsed_json
            else:
                api_items = []

            for item in api_items:
                if not isinstance(item, dict):
                    continue

                status = normalize_space(str(item.get("status", "")))
                availability = ""
                if isinstance(item.get("availability"), dict):
                    availability = str(item["availability"].get("availability", ""))

                if not is_available_status(status, availability):
                    continue

                street = normalize_space(str(item.get("street", "")))
                house_number = normalize_space(str(item.get("houseNumber", "")))
                house_number_addition = normalize_space(str(item.get("houseNumberAddition", "")))
                city = normalize_space(str(item.get("city", "")))

                address = f"{street} {house_number}".strip()
                if house_number_addition and house_number_addition.lower() != "none":
                    address = f"{address}{house_number_addition}"

                listing_id = item.get("id")
                url = ""
                if listing_id:
                    url = f"https://verhuur.makelaardijhoekstra.nl/property-detail.html?id={listing_id}"

                price = (
                    item.get("rentPrice")
                    or item.get("rentPriceExclVat")
                    or item.get("rentPriceInclVat")
                    or (item.get("pimprices", {}) if isinstance(item.get("pimprices"), dict) else {}).get("pricing", {}).get("rent", [{}])[0].get("priceInclVat")
                )

                add_home(address, city, url, price, status)

            if self.homes:
                return
        except json.JSONDecodeError:
            pass

        for script in soup.find_all("script", type="application/ld+json"):
            if not script.string:
                continue
            try:
                data = json.loads(script.string)
            except json.JSONDecodeError:
                continue

            stack = [data]
            while stack:
                node = stack.pop()
                if isinstance(node, dict):
                    parse_ld_node(node)
                    for value in node.values():
                        if isinstance(value, (dict, list)):
                            stack.append(value)
                elif isinstance(node, list):
                    stack.extend(node)

        # HTML fallback for card-based listings when JSON-LD is missing/incomplete.
        if not self.homes:
            card_selectors = [
                "article",
                "li",
                "div.aanbod-item",
                "div.object-item",
                "div.property-item",
                "div.search-result__item",
            ]
            for selector in card_selectors:
                for card in soup.select(selector):
                    card_text = normalize_space(card.get_text(" "))
                    if "€" not in card_text:
                        continue
                    if is_unavailable(card_text):
                        continue

                    link = card.select_one("a[href]")
                    if not link:
                        continue

                    address = ""
                    city = ""
                    for node in card.select(
                        ".address, .object-address, .property-address, [itemprop='streetAddress'], h1, h2, h3"
                    ):
                        candidate = normalize_space(node.get_text(" "))
                        if any(ch.isdigit() for ch in candidate):
                            address = candidate
                            break
                    city_node = card.select_one(".city, .object-city, .property-city, [itemprop='addressLocality']")
                    if city_node:
                        city = normalize_space(city_node.get_text(" "))
                    elif address and "," in address:
                        address, city = [part.strip() for part in address.split(",", 1)]

                    price_match = re.search(r"€\s*([\d\.\,]+)", card_text)
                    if not price_match:
                        continue

                    add_home(address, city, link.get("href", ""), price_match.group(1), card_text)

    def parse_yourhouse(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")

        for res in soup.select("article.objectcontainer"):
            link = res.select_one("a.sys-property-link[href]")
            heading = res.select_one(".obj_address")
            if not link or not heading:
                continue

            href = str(link["href"])
            # Only rental listings (skip /woningaanbod/koop/...)
            if "/huur/" not in href:
                continue

            # The heading is prefixed with the listing status, e.g.
            # "Te huur: ...", "Verhuurd: ...", "Onder optie: ...". Only the
            # "Te huur" listings are actually available.
            heading_text = " ".join(heading.get_text(" ", strip=True).split())
            if ":" not in heading_text:
                continue
            status, _, location = heading_text.partition(":")
            if status.strip().lower() != "te huur":
                continue

            # location is "<street> <number>, <postcode> <city>"
            if "," not in location:
                continue
            address, _, city = location.partition(",")
            address = address.strip()
            if not re.search(r"\d", address):
                continue
            city = re.sub(r"^\d{4}\s?[A-Za-z]{2}\s+", "", city.strip()).strip()
            if not city:
                continue

            price_tag = res.select_one(".obj_price")
            if not price_tag:
                continue
            amount_match = re.search(r"(\d[\d\.]*)", price_tag.get_text(" ", strip=True))
            if not amount_match:
                continue
            price = amount_match.group(1).replace(".", "")
            if not price.isdigit():
                continue

            home = Home(agency="yourhouse")
            home.address = address
            home.city = city
            home.url = parse.urljoin("https://your-house.nl", href.split("?")[0])
            home.price = int(price)

            sqm_tag = res.select_one(".object_sqfeet")
            if sqm_tag:
                sqm_match = re.search(r"(\d[\d\.]*)\s*m²", sqm_tag.get_text(" ", strip=True))
                if sqm_match:
                    home.sqm = int(sqm_match.group(1).replace(".", ""))

            self.homes.append(home)

    def parse_woonstadrotterdam(self, r: requests.models.Response):
        results = json.loads(r.content)["items"]

        # "Reacties gesloten" listings stay in the feed after applications close
        available_states = {"beschikbaar", "binnenkort beschikbaar"}

        for res in results:
            with self._skip_bad_listing("woonstadrotterdam"):
                state = ((res.get("state") or {}).get("name") or "").strip().lower()
                if state not in available_states:
                    continue

                # New-build project types ("Type A.1.1 ...") have no unit address
                address = ((res.get("unit") or {}).get("address")) or {}
                street = (address.get("street") or "").strip()
                number = address.get("number")
                city = (address.get("city") or "").strip()
                if not street or not number or not city:
                    continue

                try:
                    price = int(float(res["rentInfo"]["price"]))
                except (KeyError, TypeError, ValueError):
                    continue
                if price <= 0:
                    continue

                # Matches the site's own naming: "Rusthoflaan 3A", "Paradijslaan 6 D"
                house = f"{number}{(address.get('houseletter') or '').strip()}"
                addition = (address.get("addition") or "").strip()
                if addition:
                    house += f" {addition}"

                home = Home(agency="woonstadrotterdam")
                home.address = f"{street} {house}"
                home.city = city.title()
                home.url = f"https://www.woonstadrotterdam.nl/aanbod/vrije-sector-huurwoning/{res['webSettings']['url']}"
                home.price = price

                surface = ((res["unit"].get("propertySpecification")) or {}).get("surface")
                if isinstance(surface, (int, float)) and 0 < surface < 2000:
                    home.sqm = int(surface)

                self.homes.append(home)

    def parse_housinganywhere(self, r: requests.models.Response):
        # Search index hits; the query itself filters on isSearchable (bookable) listings
        results = json.loads(r.content)["hits"]

        for res in results:
            if res.get("isSearchable") is False:
                continue

            street = " ".join((res.get("street") or "").split())
            city = (res.get("city") or "").strip()
            path = res.get("path")
            if not street or not city or not path:
                continue

            try:
                price = int(float(res["priceEUR"]))
            except (KeyError, TypeError, ValueError):
                continue
            if price <= 0:
                continue

            # House numbers are never shown (only the street), and one street often has
            # several rooms, so append the price to keep the address a usable identifier
            address = street
            if not re.search(r"\d", address):
                address += f" [€{price}]"

            home = Home(agency="housinganywhere")
            home.address = address
            home.city = city
            home.url = f"https://housinganywhere.com{parse.quote(path)}"
            home.price = price

            # Total size for whole homes, room size for (shared) rooms
            try:
                sqm = int(float(res.get("propertySize")))
                if 0 < sqm < 2000:
                    home.sqm = sqm
            except (TypeError, ValueError):
                pass

            self.homes.append(home)

    def parse_kamernet(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")
        script = soup.find("script", id="__NEXT_DATA__", type="application/json")
        if not script or not script.string:
            return
        data = json.loads(script.string)
        results = data["props"]["pageProps"]["targetPageProps"]["findListingsResponse"].get("listings") or []

        # listingType -> URL slug, as used in the site's own listing links
        type_slugs = {1: "kamer", 2: "appartement", 4: "studio", 8: "anti-kraak", 16: "studentenwoning"}

        for res in results:
            type_slug = type_slugs.get(res.get("listingType"))
            street = " ".join((res.get("street") or "").split())
            city = (res.get("city") or "").strip()
            street_slug = res.get("streetSlug")
            city_slug = res.get("citySlug")
            listing_id = res.get("listingId")
            if not type_slug or not street or not city or not street_slug or not city_slug or not listing_id:
                continue

            try:
                price = int(float(res["totalRentalPrice"]))
            except (KeyError, TypeError, ValueError):
                continue
            if price <= 0:
                continue

            # Only the street is shown, never a house number, so append the price
            # to keep the address a usable identifier
            address = street
            if not re.search(r"\d", address):
                address += f" [€{price}]"

            home = Home(agency="kamernet")
            home.address = address
            home.city = city
            home.url = f"https://kamernet.nl/huren/{type_slug}-{city_slug}/{street_slug}/{type_slug}-{listing_id}"
            home.price = price

            try:
                sqm = int(float(res.get("surfaceArea")))
                if 0 < sqm < 2000:
                    home.sqm = sqm
            except (TypeError, ValueError):
                pass

            self.homes.append(home)

    def parse_mfvastgoed(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")

        for res in soup.select("div.object"):
            with self._skip_bad_listing("mfvastgoed"):
                link = res.select_one("a.sys-property-link[href]")
                heading = res.select_one("h2")
                if not link or not heading:
                    continue

                href = str(link["href"])
                if "/huur/" not in href:
                    continue

                # The heading is "<status>: <street> <number>, <postcode> <city>",
                # e.g. "Te huur: Isabellastraat 53, 4811JZ Breda" or "Verhuurd: ...".
                # Only the "Te huur" listings are available.
                heading_text = " ".join(heading.get_text(" ", strip=True).split())
                status, _, location = heading_text.partition(":")
                if status.strip().lower() != "te huur":
                    continue

                address, _, city = location.partition(",")
                address = address.strip()
                city = re.sub(r"^\d{4}\s?[A-Za-z]{2}\s+", "", city.strip()).strip()
                if not address or not city:
                    raise ValueError(f"Unexpected heading: {heading_text!r}")

                price_tag = res.select_one(".object_price")
                amount_match = re.search(r"(\d[\d\.]*)", price_tag.get_text(" ", strip=True)) if price_tag else None
                if not amount_match:
                    raise ValueError(f"No price for {heading_text!r}")

                home = Home(agency="mfvastgoed")
                home.address = address
                home.city = city
                home.url = parse.urljoin("https://www.mfvastgoed.nl", href.split("?")[0])
                home.price = int(amount_match.group(1).replace(".", ""))

                # Seen as: <span title="Woonoppervlakte">58 m²</span>
                sqm_tag = res.select_one('[title="Woonoppervlakte"]') or res.select_one(".object_sqfeet")
                if sqm_tag:
                    sqm_match = re.search(r"(\d+)\s*m", sqm_tag.get_text(" ", strip=True))
                    if sqm_match and 0 < int(sqm_match.group(1)) < 2000:
                        home.sqm = int(sqm_match.group(1))

                self.homes.append(home)

    def parse_househunting(self, r: requests.models.Response):
        soup = BeautifulSoup(r.content, "html.parser")

        for res in soup.select("li.location"):
            with self._skip_bad_listing("househunting"):
                # The badge image is for-rent_nl.png, for-sale_nl.png, etc.
                badge = res.select_one(".type_badge img")
                if badge and "for-rent" not in str(badge.get("src", "")):
                    continue

                # Labels seen: "Nieuw", "Tophuis", "Aanbevolen", "Verhuurd",
                # "Verhuurd onder voorbehoud"
                label = res.select_one(".location_lable")
                label_text = label.get_text(" ", strip=True).lower() if label else ""
                if label_text.startswith("verhuurd") or "optie" in label_text:
                    continue

                link = res.select_one("a[href]")
                street_tag = res.select_one(".location_street")
                # There is a second, hidden .location_city with the office's city
                city_tag = res.select_one(".location_address .location_city")
                price_tag = res.select_one(".location_price")
                if not link or not street_tag or not city_tag or not price_tag:
                    raise ValueError("Listing card is missing fields")

                street = " ".join(street_tag.get_text(" ", strip=True).split())
                city = city_tag.get_text(" ", strip=True)
                amount_match = re.search(r"(\d[\d\.]*)", price_tag.get_text(" ", strip=True))
                if not street or not city or not amount_match:
                    raise ValueError(f"Unexpected listing card: {street!r}, {city!r}")
                price = int(amount_match.group(1).replace(".", ""))
                # Placeholder prices like "€1,-" show up on some listings
                if price < 50:
                    continue

                # Only the street is shown, never a house number, so append the price
                # to keep the address a usable identifier
                address = street
                if not re.search(r"\d", address):
                    address += f" [€{price}]"

                home = Home(agency="househunting")
                home.address = address
                home.city = city
                home.url = parse.urljoin("https://househunting.nl", str(link["href"]).split("?")[0])
                home.price = price
                self.homes.append(home)

    def parse_hefwonen(self, r: requests.models.Response):
        results = json.loads(r.content)

        for res in results:
            with self._skip_bad_listing("hefwonen"):
                # Homes under option stay in the feed, the site itself only shows "available"
                if res["status"]["code"] != "available":
                    continue

                address = res["address"]
                street = (address["street"] or "").strip()
                # house_number already contains the extension ("270D")
                number = (address["house_number"] or "").strip()
                city = (address["location"] or "").strip()
                if not street or not number or not city:
                    continue

                home = Home(agency="hefwonen")
                home.address = f"{street} {number}"
                # Some listings have the city in caps ("ROTTERDAM")
                home.city = city.title() if city.isupper() else city
                home.url = f"https://huuraanbod.hefwonen.nl/huuraanbod/{res['slug']}"
                home.price = int(res["handover"]["price"])

                sqm = res["characteristic"]["living_area"]
                if isinstance(sqm, (int, float)) and 0 < sqm < 2000:
                    home.sqm = int(sqm)

                self.homes.append(home)
